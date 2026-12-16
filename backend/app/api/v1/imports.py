"""Authenticated, tenant-scoped CSV preview and confirmed import API."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.auth import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.all_models import AuditLog, ImportJob, RuleSet, SearchSession
from app.services.data_policy import DataPolicyError, evaluate_user_import
from app.services.discovery_locations import public_location_catalog
from app.tasks.import_task import _row_identity, process_import
from app.services.seed import seed_default_rules

router = APIRouter()
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_ROWS = 500
MAX_COLUMNS = 32
PREVIEW_TTL_SECONDS = 3600
CANONICAL_FIELDS = ("name", "website", "phone", "address", "city", "country", "category", "source_information")
HEADER_ALIASES = {
    "name": {"name", "business_name", "business", "company", "company_name"},
    "website": {"website", "url", "business_website", "web"},
    "phone": {"phone", "telephone", "business_phone", "phone_number"},
    "address": {"address", "formatted_address", "street_address"},
    "city": {"city", "locality", "town"},
    "country": {"country", "country_name"},
    "category": {"category", "business_category", "niche"},
    "source_information": {"source", "source_information", "data_source", "provenance"},
}


class ImportConfirmation(BaseModel):
    permission_confirmed: bool


def _normalized_header(header: str) -> str:
    return "_".join("".join(ch.lower() if ch.isalnum() else " " for ch in header).split())


def _auto_mapping(headers: list[str]) -> dict[str, str]:
    normalized = {header: _normalized_header(header) for header in headers}
    result = {}
    for field, aliases in HEADER_ALIASES.items():
        for header, key in normalized.items():
            if key in aliases:
                result[field] = header
                break
    return result


def _validate_cell(row: dict[str, str], field: str, maximum: int, required: bool = False) -> tuple[str | None, str | None]:
    value = (row.get(field) or "").strip()
    if required and not value:
        return None, f"{field}_required"
    if len(value) > maximum:
        return None, f"{field}_too_long"
    return (value or None), None


def _normalize_record(raw: dict[str, str], row_number: int) -> tuple[dict[str, Any] | None, list[str]]:
    limits = {"name": 240, "website": 2048, "phone": 128, "address": 1000, "city": 120, "country": 100, "category": 120, "source_information": 240}
    record: dict[str, Any] = {"row_number": row_number}
    errors: list[str] = []
    for field, maximum in limits.items():
        value, error = _validate_cell(raw, field, maximum, required=field in {"name", "source_information"})
        if error:
            errors.append(error)
        else:
            record[field] = value
    website = record.get("website")
    if website:
        parsed = urlsplit(website)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            errors.append("website_invalid")
    source = record.get("source_information")
    if source:
        try:
            evaluate_user_import(source, True)
        except DataPolicyError as exc:
            errors.append(exc.code)
    if errors:
        return None, errors
    return record, []


async def _read_csv(upload: UploadFile, mapping_json: str | None) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str], dict[str, str]]:
    if not (upload.filename or "").casefold().endswith(".csv"):
        raise HTTPException(status_code=415, detail="Upload a .csv file")
    content = bytearray()
    while True:
        chunk = await upload.read(64 * 1024)
        if not chunk:
            break
        content.extend(chunk)
        if len(content) > MAX_FILE_BYTES:
            raise HTTPException(status_code=413, detail="CSV file exceeds the 2 MB limit")
    try:
        decoded = bytes(content).decode("utf-8-sig")
        parsed = csv.reader(io.StringIO(decoded, newline=""), strict=True)
        headers = next(parsed, None)
    except (UnicodeDecodeError, csv.Error, StopIteration) as exc:
        raise HTTPException(status_code=422, detail="CSV must be valid UTF-8 with a readable header") from exc
    if not headers or len(headers) > MAX_COLUMNS or any(not header.strip() for header in headers):
        raise HTTPException(status_code=422, detail="CSV header is empty or has too many columns")
    if len({_normalized_header(header) for header in headers}) != len(headers):
        raise HTTPException(status_code=422, detail="CSV contains duplicate column names")
    mapping = _auto_mapping(headers)
    if mapping_json:
        try:
            supplied = json.loads(mapping_json)
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=422, detail="Column mapping must be valid JSON") from exc
        if not isinstance(supplied, dict) or any(field not in CANONICAL_FIELDS for field in supplied):
            raise HTTPException(status_code=422, detail="Column mapping contains an unsupported field")
        if any(header not in headers for header in supplied.values()):
            raise HTTPException(status_code=422, detail="Column mapping refers to a missing CSV header")
        mapping.update(supplied)
    if "name" not in mapping or "source_information" not in mapping:
        raise HTTPException(status_code=422, detail={
            "code": "column_mapping_required",
            "headers": headers,
            "suggested_column_mapping": mapping,
            "required_fields": ["name", "source_information"],
        })
    rows: list[dict[str, Any]] = []
    invalid: list[dict[str, Any]] = []
    seen: set[str] = set()
    try:
        for row_number, cells in enumerate(parsed, start=2):
            if row_number - 1 > MAX_ROWS:
                raise HTTPException(status_code=413, detail="CSV exceeds the 500 row limit")
            if not cells or not any(cell.strip() for cell in cells):
                continue
            if len(cells) != len(headers):
                invalid.append({"row": row_number, "errors": ["column_count_mismatch"]})
                continue
            by_field = {field: cells[headers.index(header)] for field, header in mapping.items()}
            record, errors = _normalize_record(by_field, row_number)
            if record:
                identity = _row_identity(record)
                if identity in seen:
                    invalid.append({"row": row_number, "errors": ["duplicate_in_file"]})
                else:
                    seen.add(identity)
                    rows.append(record)
            else:
                invalid.append({"row": row_number, "errors": errors})
    except csv.Error as exc:
        raise HTTPException(status_code=422, detail="CSV contains malformed quoting or row syntax") from exc
    return rows, invalid, headers, mapping


def _job_payload(job: ImportJob) -> dict[str, Any]:
    return {
        "id": str(job.id), "status": job.status, "total_rows": job.total_rows,
        "valid_rows": len(job.rows_json or []) if job.status == "preview" else job.processed_rows,
        "processed_rows": job.processed_rows, "duplicate_rows": job.duplicate_rows,
        "invalid_rows": job.invalid_rows or [], "error_code": job.error_code,
        "permission_confirmed": job.permission_confirmed,
        "expires_at": job.expires_at.isoformat() if job.expires_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        "session_id": str(job.session_id) if job.session_id else None,
    }


async def _expire_previews(db: AsyncSession, user_id: UUID) -> None:
    now = datetime.utcnow()
    expired = (await db.execute(select(ImportJob).where(
        ImportJob.user_id == user_id, ImportJob.status == "preview", ImportJob.expires_at < now,
    ))).scalars().all()
    for job in expired:
        job.status = "expired"
        job.rows_json = []
        job.completed_at = now
    if expired:
        await db.commit()


@router.get("/template.csv")
async def csv_template():
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["Business Name", "Website", "Phone", "Address", "City", "Country", "Category", "Source Information"])
    writer.writerow(["", "", "", "", "", "", "", ""])
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode("utf-8-sig")),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=leadmap-import-template.csv"},
    )


@router.post("/preview")
async def preview_import(
    file: UploadFile = File(...),
    column_mapping: str | None = Form(default=None),
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    await _expire_previews(db, user_id)
    rows, invalid, headers, mapping = await _read_csv(file, column_mapping)
    if len(rows) + len(invalid) == 0:
        raise HTTPException(status_code=422, detail="CSV contains no business records")
    job = ImportJob(
        user_id=user_id,
        status="preview",
        rows_json=rows,
        invalid_rows=invalid,
        total_rows=len(rows) + len(invalid),
        expires_at=datetime.utcnow() + timedelta(seconds=PREVIEW_TTL_SECONDS),
    )
    db.add(job)
    db.add(AuditLog(user_id=user_id, action="csv_import_previewed", details={"row_count": job.total_rows, "valid_count": len(rows), "invalid_count": len(invalid)}))
    await db.commit()
    await db.refresh(job)
    display_rows = [{key: row.get(key) for key in ("name", "city", "country", "category")} for row in rows[:10]]
    return {"data": {**_job_payload(job), "headers": headers, "column_mapping": mapping, "preview": display_rows}, "meta": None, "errors": None}


@router.post("/{import_id}/confirm")
async def confirm_import(
    import_id: UUID,
    request: ImportConfirmation,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    await _expire_previews(db, user_id)
    job = await db.scalar(select(ImportJob).where(ImportJob.id == import_id, ImportJob.user_id == user_id).with_for_update())
    if not job:
        raise HTTPException(status_code=404, detail="Import preview not found")
    if job.status != "preview":
        raise HTTPException(status_code=409, detail="Import preview is no longer available")
    if not request.permission_confirmed:
        raise HTTPException(status_code=422, detail="Confirm that you have permission to use these records")
    if not job.rows_json:
        raise HTTPException(status_code=422, detail="CSV has no valid business rows")
    for row in job.rows_json:
        try:
            evaluate_user_import(str(row.get("source_information") or ""), True)
        except DataPolicyError as exc:
            raise HTTPException(status_code=422, detail="CSV contains a provider source that this import route does not accept") from exc
    await seed_default_rules(user_id, db)
    rule_set = await db.scalar(select(RuleSet).where(RuleSet.user_id == user_id, RuleSet.is_default.is_(True)).options(selectinload(RuleSet.rules)))
    snapshot = [{
        "id": str(rule.id), "name": rule.name, "type": rule.type, "field": rule.field,
        "operator": rule.operator, "value": rule.value, "weight": rule.weight,
        "is_enabled": rule.is_enabled,
    } for rule in (rule_set.rules if rule_set else [])]
    session = SearchSession(
        user_id=user_id, provider="user_import", category="csv_import", query="CSV import",
        city="User supplied", max_results=len(job.rows_json), mock_data_mode=False,
        rule_set_id=rule_set.id if rule_set else None, rule_snapshot=snapshot,
        status="pending",
    )
    db.add(session)
    await db.flush()
    job.session_id = session.id
    job.status = "pending"
    job.permission_confirmed = True
    await db.commit()
    try:
        process_import.delay(str(job.id), str(user_id))
    except Exception as exc:
        job.status = "failed"
        job.error_code = "worker_queue_unavailable"
        job.rows_json = []
        job.completed_at = datetime.utcnow()
        session.status = "failed"
        session.error_code = "worker_queue_unavailable"
        session.completed_at = datetime.utcnow()
        await db.commit()
        raise HTTPException(status_code=503, detail="Import worker queue is unavailable") from exc
    db.add(AuditLog(user_id=user_id, action="csv_import_confirmed", details={"import_id": str(job.id), "row_count": len(job.rows_json)}))
    await db.commit()
    await db.refresh(job)
    return {"data": _job_payload(job), "meta": None, "errors": None}


@router.get("")
async def list_imports(db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    await _expire_previews(db, user_id)
    jobs = (await db.execute(select(ImportJob).where(ImportJob.user_id == user_id).order_by(ImportJob.created_at.desc()).limit(50))).scalars().all()
    return {"data": [_job_payload(job) for job in jobs], "meta": None, "errors": None}


@router.get("/{import_id}")
async def get_import(import_id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    await _expire_previews(db, user_id)
    job = await db.scalar(select(ImportJob).where(ImportJob.id == import_id, ImportJob.user_id == user_id))
    if not job:
        raise HTTPException(status_code=404, detail="Import not found")
    return {"data": _job_payload(job), "meta": None, "errors": None}


@router.post("/{import_id}/cancel")
async def cancel_import(import_id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    job = await db.scalar(select(ImportJob).where(ImportJob.id == import_id, ImportJob.user_id == user_id).with_for_update())
    if not job:
        raise HTTPException(status_code=404, detail="Import not found")
    if job.status == "preview":
        job.status = "cancelled"
        job.rows_json = []
        job.completed_at = datetime.utcnow()
    elif job.status == "pending":
        job.status = "cancelled"
        job.rows_json = []
        job.completed_at = datetime.utcnow()
        if job.session_id:
            session = await db.get(SearchSession, job.session_id)
            if session and session.status == "pending":
                session.status = "cancelled"
                session.completed_at = datetime.utcnow()
    elif job.status == "running" and job.session_id:
        session = await db.get(SearchSession, job.session_id)
        if session and session.status not in {"completed", "failed", "cancelled"}:
            session.cancel_requested = True
    await db.commit()
    await db.refresh(job)
    return {"data": _job_payload(job), "meta": None, "errors": None}
