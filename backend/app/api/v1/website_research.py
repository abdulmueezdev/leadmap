"""Tenant-scoped, append-only manual website research records."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.all_models import Place, WebsiteInvestigation
from app.services.data_policy import can_analyze
from app.services.website_intelligence.safety import WebsiteInspectionError, normalize_http_url

router = APIRouter()
STATES = {
    "source_provided", "independently_corroborated", "user_supplied", "awaiting_verification",
    "not_found_within_scope", "unknown", "absence_confirmed", "social_profile_only",
}
METHODS = {"provider_source", "manual_web_search", "direct_business_confirmation", "official_social_profile", "other"}
SOURCE_MARKERS = {"provider_record", "direct_business_confirmation", "official_social_profile", "user_observation"}
SOCIAL_HOSTS = (
    "facebook.com", "instagram.com", "threads.net", "twitter.com", "x.com", "linkedin.com",
    "tiktok.com", "linktr.ee", "wa.me", "youtube.com", "youtu.be",
)


def _url(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    try:
        return normalize_http_url(value.strip())
    except WebsiteInspectionError as exc:
        raise ValueError("Enter a valid public HTTP or HTTPS URL") from exc


def _social(value: str | None) -> bool:
    if not value:
        return False
    from urllib.parse import urlsplit
    host = (urlsplit(value).hostname or "").casefold().rstrip(".")
    return any(host == suffix or host.endswith("." + suffix) for suffix in SOCIAL_HOSTS)


class WebsiteInvestigationInput(BaseModel):
    status: Literal[
        "source_provided", "independently_corroborated", "user_supplied", "awaiting_verification",
        "not_found_within_scope", "unknown", "absence_confirmed", "social_profile_only",
    ]
    candidate_website_url: str | None = Field(default=None, max_length=2048)
    search_scope: str = Field(min_length=10, max_length=500)
    sources_checked: list[str] = Field(default_factory=list, max_length=10)
    verification_method: Literal[
        "provider_source", "manual_web_search", "direct_business_confirmation", "official_social_profile", "other"
    ]
    rationale: str = Field(min_length=12, max_length=500)
    remaining_uncertainty: str = Field(min_length=3, max_length=500)
    checked_at: datetime | None = None

    @field_validator("candidate_website_url")
    @classmethod
    def normalize_candidate(cls, value):
        return _url(value)

    @field_validator("search_scope", "rationale", "remaining_uncertainty")
    @classmethod
    def trim_text(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value

    @field_validator("sources_checked")
    @classmethod
    def validate_sources(cls, values):
        result = []
        for value in values:
            value = value.strip()
            if value in SOURCE_MARKERS:
                result.append(value)
                continue
            result.append(_url(value))
        return list(dict.fromkeys(result))

    @model_validator(mode="after")
    def validate_evidence(self):
        if self.status == "independently_corroborated":
            if not self.candidate_website_url or not self.sources_checked:
                raise ValueError("Corroboration requires a candidate website and at least one source checked")
            if self.verification_method in {"provider_source", "official_social_profile"}:
                raise ValueError("Use a manual source or direct business confirmation to corroborate a website")
        if self.status == "user_supplied" and not self.candidate_website_url:
            raise ValueError("A user-supplied website requires a candidate URL")
        if self.status == "source_provided" and self.verification_method != "provider_source":
            raise ValueError("Source-provided status must cite the provider record")
        if self.status == "absence_confirmed":
            if self.candidate_website_url or self.verification_method != "direct_business_confirmation":
                raise ValueError("Website absence requires explicit direct business confirmation and no candidate URL")
        if self.status == "social_profile_only":
            if not self.candidate_website_url or not _social(self.candidate_website_url):
                raise ValueError("Social-only status requires a recognized public social profile URL")
        if self.checked_at and self.checked_at.tzinfo:
            self.checked_at = self.checked_at.astimezone(timezone.utc).replace(tzinfo=None)
        return self


def _payload(row: WebsiteInvestigation) -> dict:
    return {
        "id": str(row.id), "place_id": str(row.place_id), "status": row.status,
        "candidate_website_url": row.candidate_website_url, "search_scope": row.search_scope,
        "sources_checked": row.sources_checked or [], "verification_method": row.verification_method,
        "rationale": row.rationale, "remaining_uncertainty": row.remaining_uncertainty,
        "checked_at": row.checked_at.isoformat() + "Z", "created_at": row.created_at.isoformat() + "Z",
        "actor": str(row.user_id),
    }


@router.get("/leads/{place_id}/website-investigations")
async def list_investigations(place_id: UUID, db: AsyncSession = Depends(get_db),
                              user_id: UUID = Depends(get_current_user)):
    place = await db.scalar(select(Place).where(Place.id == place_id, Place.user_id == user_id))
    if not place or not can_analyze(place.source_provider, place.license_id, place.source_provenance):
        raise HTTPException(status_code=404, detail="Lead not found")
    rows = (await db.scalars(select(WebsiteInvestigation).where(
        WebsiteInvestigation.place_id == place_id, WebsiteInvestigation.user_id == user_id,
    ).order_by(WebsiteInvestigation.checked_at.desc(), WebsiteInvestigation.id.desc()).limit(50))).all()
    return {"data": {"current_url": place.website, "website_status": place.website_status,
                      "association_status": place.website_association_status,
                      "history": [_payload(row) for row in rows]}, "meta": None, "errors": None}


@router.post("/leads/{place_id}/website-investigations", status_code=201)
async def record_investigation(place_id: UUID, request: WebsiteInvestigationInput,
                               db: AsyncSession = Depends(get_db),
                               user_id: UUID = Depends(get_current_user)):
    place = await db.scalar(select(Place).where(
        Place.id == place_id, Place.user_id == user_id,
    ).with_for_update())
    if not place or not can_analyze(place.source_provider, place.license_id, place.source_provenance):
        raise HTTPException(status_code=404, detail="Lead not found")
    from app.models.all_models import WebsiteAudit
    pending = await db.scalar(select(WebsiteAudit.id).where(
        WebsiteAudit.place_id == place_id, WebsiteAudit.user_id == user_id,
        WebsiteAudit.status.in_(("pending", "running")),
    ).limit(1))
    if pending:
        raise HTTPException(status_code=409, detail="Finish or cancel the active audit before changing website status")

    checked = request.checked_at or datetime.utcnow()
    row = WebsiteInvestigation(
        user_id=user_id, place_id=place_id, status=request.status,
        candidate_website_url=request.candidate_website_url, search_scope=request.search_scope,
        sources_checked=request.sources_checked,
        verification_method=request.verification_method, rationale=request.rationale,
        remaining_uncertainty=request.remaining_uncertainty, checked_at=checked,
    )
    db.add(row)
    if request.status == "independently_corroborated":
        place.website = request.candidate_website_url
        place.website_status = "present"
        place.website_source = "user"
        place.website_association_status = "verified_official"
        place.website_identity_evidence = {"source": "user_recorded_corroboration", "investigation_id": str(row.id)}
        place.website_associated_at = checked
        place.website_inspected_at = None
    elif request.status in {"user_supplied", "awaiting_verification"}:
        if request.candidate_website_url:
            place.website = request.candidate_website_url
            place.website_status = "present"
            place.website_source = "user"
            place.website_association_status = "user_supplied"
            place.website_identity_evidence = {}
            place.website_associated_at = checked
            place.website_inspected_at = None
    elif request.status == "source_provided":
        if request.candidate_website_url:
            place.website = request.candidate_website_url
            place.website_status = "present"
            place.website_source = "provider"
            place.website_association_status = "provider_supplied"
            place.website_identity_evidence = {"source": "provider_record", "investigation_id": str(row.id)}
            place.website_associated_at = checked
            place.website_inspected_at = None
    elif request.status == "absence_confirmed":
        place.website = None
        place.website_status = "absent"
        place.website_source = None
        place.website_association_status = "confirmed_absent"
        place.website_identity_evidence = {"source": "direct_business_confirmation", "investigation_id": str(row.id)}
        place.website_associated_at = checked
        place.website_inspected_at = None
    elif request.status in {"not_found_within_scope", "unknown", "social_profile_only"}:
        place.website = None
        place.website_status = "unknown"
        place.website_source = None
        place.website_association_status = "unavailable"
        place.website_identity_evidence = {"investigation_id": str(row.id)}
        place.website_associated_at = checked
        place.website_inspected_at = None
    await db.commit()
    await db.refresh(row)
    return {"data": _payload(row), "meta": None, "errors": None}
