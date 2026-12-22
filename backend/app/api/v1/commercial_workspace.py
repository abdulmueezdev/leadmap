"""Evidence-linked commercial planning and unsent proposal drafts."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import and_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.v1.prospects import _get_visible_prospect
from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.all_models import (
    Place, ProjectPlan, Proposal, ProposalRevision, QualificationProfile, QualificationResult,
    WebsiteAudit, WebsiteFinding, WebsiteInvestigation,
)
from app.services.qualification import AUDIT_FRESH_DAYS
from app.services.commercial_workspace import (
    ProposalPricing, SERVICE_CATALOG, SERVICE_LABELS, canonical_evidence_snapshot, calculate_pricing,
    evaluate_commercial_recommendations, frozen_proposal_snapshot, observation_payload,
    project_plan_template,
)
from app.services.qualification_store import inputs as current_qualification_inputs
from app.services.website_intelligence.safety import WebsiteInspectionError, normalize_http_url

router = APIRouter()
SERVICE_IDS = frozenset(SERVICE_LABELS)


def _clean_lines(value: list[str] | None) -> list[str] | None:
    if value is None:
        return value
    cleaned = [item.strip() for item in value]
    if any(not item or len(item) > 500 for item in cleaned):
        raise ValueError("Each entry must contain 1 to 500 characters")
    if len(cleaned) != len(set(cleaned)):
        raise ValueError("Entries must be unique")
    return cleaned


def _validate_services(value: list[str]) -> list[str]:
    if not value or len(value) > 9 or len(value) != len(set(value)) or any(item not in SERVICE_IDS for item in value):
        raise ValueError("Choose one or more unique services from the LeadMap catalog")
    return value


class PlanMilestone(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)
    duration: str = Field(default="", max_length=120)


class PlanEstimate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=120)
    hours: Decimal = Field(ge=0, max_digits=8, decimal_places=2)
    note: str = Field(default="", max_length=300)


class ProjectPlanContent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    selected_services: list[str] = Field(min_length=1, max_length=9)
    objectives: list[str] = Field(default_factory=list, max_length=30)
    requirements: list[str] = Field(default_factory=list, max_length=30)
    deliverables: list[str] = Field(default_factory=list, max_length=30)
    milestones: list[PlanMilestone] = Field(default_factory=list, max_length=20)
    estimates: list[PlanEstimate] = Field(default_factory=list, max_length=30)
    assumptions: list[str] = Field(default_factory=list, max_length=30)
    dependencies: list[str] = Field(default_factory=list, max_length=30)
    client_confirmations: list[str] = Field(default_factory=list, max_length=30)
    out_of_scope: list[str] = Field(default_factory=list, max_length=30)
    internal_notes: str = Field(default="", max_length=3000)

    @field_validator("selected_services")
    @classmethod
    def valid_services(cls, value):
        return _validate_services(value)

    @field_validator("objectives", "requirements", "deliverables", "assumptions", "dependencies",
                     "client_confirmations", "out_of_scope")
    @classmethod
    def clean_lines(cls, value):
        return _clean_lines(value)

    @field_validator("internal_notes")
    @classmethod
    def trim_notes(cls, value):
        return value.strip()


class ProjectPlanCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=160)
    selected_services: list[str] = Field(min_length=1, max_length=9)
    content: ProjectPlanContent | None = None

    @field_validator("title")
    @classmethod
    def trim_title(cls, value):
        return value.strip()

    @field_validator("selected_services")
    @classmethod
    def valid_services(cls, value):
        return _validate_services(value)

    @model_validator(mode="after")
    def content_services_match(self):
        if self.content is not None and set(self.content.selected_services) != set(self.selected_services):
            raise ValueError("Project content must use the selected services")
        return self


class ProjectPlanPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=160)
    content: ProjectPlanContent | None = None
    archived: bool | None = None

    @field_validator("title")
    @classmethod
    def trim_title(cls, value):
        return value.strip() if value is not None else None


class ProposalContent(BaseModel):
    """Editable draft text. Verified observations are never accepted here."""
    model_config = ConfigDict(extra="forbid")
    client_overview: str = Field(default="", max_length=4000)
    objectives: list[str] = Field(default_factory=list, max_length=30)
    assumptions: list[str] = Field(default_factory=list, max_length=30)
    questions_for_confirmation: list[str] = Field(default_factory=list, max_length=30)
    scope: list[str] = Field(default_factory=list, max_length=40)
    deliverables: list[str] = Field(default_factory=list, max_length=40)
    timeline: list[PlanMilestone] = Field(default_factory=list, max_length=20)
    exclusions: list[str] = Field(default_factory=list, max_length=30)
    next_steps: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("client_overview")
    @classmethod
    def trim_overview(cls, value):
        return value.strip()

    @field_validator("objectives", "assumptions", "questions_for_confirmation", "scope", "deliverables",
                     "exclusions", "next_steps")
    @classmethod
    def clean_lines(cls, value):
        return _clean_lines(value)


class ProposalCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=180)
    project_plan_id: UUID | None = None
    status: Literal["draft", "prepared"] = "draft"
    content: ProposalContent = Field(default_factory=ProposalContent)
    pricing: ProposalPricing = Field(default_factory=ProposalPricing)

    @field_validator("title")
    @classmethod
    def trim_title(cls, value):
        return value.strip()


class ProposalPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=180)
    project_plan_id: UUID | None = None
    status: Literal["draft", "prepared"] | None = None
    content: ProposalContent | None = None
    pricing: ProposalPricing | None = None
    archived: bool | None = None
    reviewed_evidence_digest: str | None = Field(default=None, min_length=64, max_length=64)

    @field_validator("title")
    @classmethod
    def trim_title(cls, value):
        return value.strip() if value is not None else None

    @field_validator("reviewed_evidence_digest")
    @classmethod
    def valid_reviewed_digest(cls, value):
        if value is not None and any(character not in "0123456789abcdef" for character in value):
            raise ValueError("Evidence digest must be a lowercase SHA-256 value")
        return value


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


async def _current_evidence(db: AsyncSession, user_id: UUID, place: Place) -> dict[str, Any]:
    """Load only the latest audit for the currently associated normalized URL."""
    canonical = None
    try:
        canonical = normalize_http_url(place.website) if place.website else None
    except WebsiteInspectionError:
        canonical = None
    audit = await db.scalar(select(WebsiteAudit).where(
        WebsiteAudit.user_id == user_id,
        WebsiteAudit.place_id == place.id,
        WebsiteAudit.status.in_(("completed", "partial", "failed", "cancelled")),
    ).order_by(WebsiteAudit.created_at.desc(), WebsiteAudit.id.desc()).limit(1).options(
        selectinload(WebsiteAudit.findings), selectinload(WebsiteAudit.recommendations),
        selectinload(WebsiteAudit.pages), selectinload(WebsiteAudit.contacts),
    ))
    if audit:
        try:
            audited_url = normalize_http_url(audit.website_url) if audit.website_url else None
        except WebsiteInspectionError:
            audited_url = None
        if not canonical or audited_url != canonical:
            audit = None

    conflicts = (await db.scalars(select(WebsiteInvestigation).where(
        WebsiteInvestigation.user_id == user_id,
        WebsiteInvestigation.place_id == place.id,
        WebsiteInvestigation.status.in_(("contradicted", "user_attested_absence")),
        WebsiteInvestigation.canonical_effect == "conflict_recorded",
    ).order_by(WebsiteInvestigation.created_at.desc(), WebsiteInvestigation.id.desc()).limit(20))).all()
    def conflict_matches(item):
        if item.status == "contradicted" or not item.candidate_website_url:
            return True
        try:
            return bool(canonical and normalize_http_url(item.candidate_website_url) == canonical)
        except WebsiteInspectionError:
            return False
    relevant_conflict = next((item for item in conflicts if conflict_matches(item)), None)
    unresolved_conflict = bool(relevant_conflict and (audit is None or relevant_conflict.checked_at >= audit.created_at))
    identity_current = bool(
        audit and not unresolved_conflict
        and place.website_association_status == "verified_official"
        and audit.identity_status == "verified_official"
    )
    findings = list(audit.findings) if audit else []
    findings.sort(key=lambda row: (row.created_at or datetime.min, str(row.id)))

    qualification_by_service: dict[str, str] = {}
    current_qualification_digest = None
    qualification_rows = (await db.execute(
        select(QualificationResult, QualificationProfile)
        .join(QualificationProfile, and_(QualificationProfile.id == QualificationResult.profile_id,
                                         QualificationProfile.user_id == QualificationResult.user_id))
        .where(QualificationResult.user_id == user_id, QualificationResult.place_id == place.id)
        .order_by(QualificationResult.calculated_at.desc(), QualificationResult.id.desc()).limit(100)
    )).all()
    now_naive = datetime.utcnow()
    seen_profiles: set[UUID] = set()
    for result, profile in qualification_rows:
        if profile.id in seen_profiles:
            continue
        seen_profiles.add(profile.id)
        if result.expires_at and result.expires_at <= now_naive:
            continue
        _, current_digest, _ = await current_qualification_inputs(db, user_id, place, profile, now_naive)
        if current_digest != result.input_digest:
            continue
        current_qualification_digest = result.input_digest
        for service_row in (result.result or {}).get("services", []):
            service = service_row.get("service")
            if service in SERVICE_IDS and service not in qualification_by_service:
                qualification_by_service[service] = service_row.get("status", "Not calculated")

    recommendation_data = evaluate_commercial_recommendations(
        place=place, audit=audit, findings=findings, identity_current=identity_current,
        qualification_by_service=qualification_by_service,
    )
    snapshot = canonical_evidence_snapshot(
        place=place, audit=audit, findings=findings,
        qualification_digest=current_qualification_digest,
        identity_current=identity_current,
    )
    snapshot["unresolved_identity_conflict"] = unresolved_conflict
    snapshot["references"] = {
        "audit_id": snapshot["audit_id"],
        "finding_ids": snapshot["finding_refs"],
        "captured_at": snapshot["captured_at"],
        "state": snapshot["state"],
        "freshness_days": AUDIT_FRESH_DAYS,
    }
    current_observations = [observation_payload(row, audit) for row in findings] if (
        audit and audit.status == "completed" and recommendation_data["evidence_state"] == "current"
    ) else []
    return {"snapshot": snapshot, "recommendations": recommendation_data,
            "verified_observations": current_observations}


def _plan_payload(row: ProjectPlan) -> dict[str, Any]:
    return {"id": str(row.id), "prospect_id": str(row.prospect_id), "title": row.title,
            "content": row.content, "version": row.version, "archived": row.archived_at is not None,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "updated_at": row.updated_at.isoformat() if row.updated_at else None}


def _pricing_payload(pricing_raw: dict[str, Any]) -> dict[str, Any]:
    try:
        pricing = ProposalPricing.model_validate(pricing_raw or {})
        return calculate_pricing(pricing)
    except Exception:
        return {"currency": "PKR", "has_pricing": False, "calculation_error": True}


def _calculate_checked(pricing: ProposalPricing) -> dict[str, Any]:
    try:
        return calculate_pricing(pricing)
    except (ValueError, ArithmeticError) as exc:
        raise HTTPException(422, str(exc)) from exc


def _historical_evidence_stale(saved_refs: dict[str, Any], saved_digest: str,
                               current: dict[str, Any]) -> bool:
    return bool(
        saved_digest != current["digest"]
        or saved_refs.get("state") == "current" and current.get("state") != "current"
        or current.get("unresolved_identity_conflict")
    )


def _proposal_payload(row: Proposal, evidence: dict[str, Any]) -> dict[str, Any]:
    current = evidence["snapshot"]
    saved_evidence = row.evidence_refs or {}
    requires_review = _historical_evidence_stale(saved_evidence, row.evidence_digest, current)
    return {
        "id": str(row.id), "prospect_id": str(row.prospect_id),
        "project_plan_id": str(row.project_plan_id) if row.project_plan_id else None,
        "title": row.title, "status": row.status, "content": row.content,
        "pricing": row.pricing, "totals": _pricing_payload(row.pricing),
        "version": row.version, "archived": row.archived_at is not None,
        "evidence": saved_evidence,
        "verified_observations": evidence["verified_observations"] if not requires_review else [],
        "current_evidence": {"digest": current["digest"], "state": current["state"],
                             "captured_at": current["captured_at"]},
        "requires_review": requires_review,
        "verified_observations_note": "Verified observations are generated from current, identity-verified website evidence and cannot be edited as proposal text.",
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def _revision(row: Proposal, evidence: dict[str, Any], *, version: int) -> ProposalRevision:
    totals = _pricing_payload(row.pricing)
    body = frozen_proposal_snapshot(row.content or {}, row.pricing or {}, totals, row.status,
                                    row.evidence_refs or {})
    body["version"] = version
    body["title"] = row.title
    body["project_plan_id"] = str(row.project_plan_id) if row.project_plan_id else None
    body["evidence_digest"] = row.evidence_digest
    return ProposalRevision(
        user_id=row.user_id, proposal_id=row.id, prospect_id=row.prospect_id,
        place_id=row.place_id, regional_pilot_id=row.regional_pilot_id,
        version=version, snapshot=body,
    )


async def _checked_plan(db: AsyncSession, user_id: UUID, prospect_id: UUID, plan_id: UUID | None):
    if plan_id is None:
        return None
    row = await db.scalar(select(ProjectPlan).where(
        ProjectPlan.id == plan_id, ProjectPlan.user_id == user_id,
        ProjectPlan.prospect_id == prospect_id, ProjectPlan.archived_at.is_(None),
    ))
    if row is None:
        raise HTTPException(404, "Project plan not found")
    return row


@router.get("/prospects/{prospect_id}/commercial-research")
async def commercial_research(prospect_id: UUID, db: AsyncSession = Depends(get_db),
                              user_id: UUID = Depends(get_current_user)):
    prospect, place = await _get_visible_prospect(db, user_id, prospect_id)
    evidence = await _current_evidence(db, user_id, place)
    return {"data": {
        "business": {"name": place.name, "city": place.city, "category": place.primary_category,
                     "website": place.website, "website_association_status": place.website_association_status,
                     "operating_status": place.operating_status, "source_provider": place.source_provider,
                     "source_data_version": place.source_data_version, "license_id": place.license_id,
                     "attribution": place.attribution},
        "prospect": {"priority": prospect.priority, "service_interests": prospect.service_interests or [],
                     "dismissed_suggestions": prospect.dismissed_suggestions or [],
                     "project_considerations": prospect.project_considerations or "",
                     "version": prospect.version},
        "qualification_status": evidence["recommendations"]["services"],
        "evidence_state": evidence["recommendations"]["evidence_state"],
        "evidence_digest": evidence["snapshot"]["digest"],
        "captured_at": evidence["recommendations"]["evidence_captured_at"],
        "freshness_days": AUDIT_FRESH_DAYS,
        "qualification_thresholds_unchanged": True,
        "service_catalog": [{"id": service, "name": SERVICE_LABELS[service],
                             "category_scope": SERVICE_CATALOG[service]["category_scope"],
                             "verification_steps": SERVICE_CATALOG[service]["verification_steps"],
                             "possible_deliverables": SERVICE_CATALOG[service]["possible_deliverables"],
                             "project_template": SERVICE_CATALOG[service]["template"]}
                            for service in SERVICE_LABELS],
        "recommendations": evidence["recommendations"]["services"],
        "verified_observations": evidence["verified_observations"],
        "proposal_readiness": "evidence available for review" if evidence["verified_observations"] else
                              "draft assumptions and questions only",
        "recommendations_are_not_qualification_or_demand": True,
    }, "meta": None, "errors": None}


@router.get("/prospects/{prospect_id}/project-plans")
async def list_project_plans(prospect_id: UUID, db: AsyncSession = Depends(get_db),
                             user_id: UUID = Depends(get_current_user)):
    await _get_visible_prospect(db, user_id, prospect_id)
    rows = (await db.scalars(select(ProjectPlan).where(
        ProjectPlan.user_id == user_id, ProjectPlan.prospect_id == prospect_id,
    ).order_by(ProjectPlan.updated_at.desc(), ProjectPlan.id))).all()
    return {"data": [_plan_payload(row) for row in rows], "meta": None, "errors": None}


@router.post("/prospects/{prospect_id}/project-plans", status_code=201)
async def create_project_plan(prospect_id: UUID, request: ProjectPlanCreate,
                              db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    prospect, place = await _get_visible_prospect(db, user_id, prospect_id, lock=True)
    content = request.content or ProjectPlanContent.model_validate(project_plan_template(request.selected_services))
    row = ProjectPlan(user_id=user_id, prospect_id=prospect.id, place_id=place.id,
                      regional_pilot_id=prospect.regional_pilot_id, title=request.title,
                      content=content.model_dump(mode="json"), version=1)
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"data": _plan_payload(row), "meta": None, "errors": None}


@router.get("/project-plans/{plan_id}")
async def get_project_plan(plan_id: UUID, db: AsyncSession = Depends(get_db),
                           user_id: UUID = Depends(get_current_user)):
    row = await db.scalar(select(ProjectPlan).where(ProjectPlan.id == plan_id, ProjectPlan.user_id == user_id))
    if row is None:
        raise HTTPException(404, "Project plan not found")
    await _get_visible_prospect(db, user_id, row.prospect_id)
    return {"data": _plan_payload(row), "meta": None, "errors": None}


@router.patch("/project-plans/{plan_id}")
async def update_project_plan(plan_id: UUID, request: ProjectPlanPatch, db: AsyncSession = Depends(get_db),
                              user_id: UUID = Depends(get_current_user)):
    row = await db.scalar(select(ProjectPlan).where(
        ProjectPlan.id == plan_id, ProjectPlan.user_id == user_id,
    ).with_for_update())
    if row is None:
        raise HTTPException(404, "Project plan not found")
    await _get_visible_prospect(db, user_id, row.prospect_id)
    if row.version != request.version:
        raise HTTPException(409, "Project plan changed elsewhere. Refresh and retry.")
    supplied = request.model_fields_set
    changed = False
    if "title" in supplied and request.title is not None and request.title != row.title:
        row.title = request.title
        changed = True
    if "content" in supplied and request.content is not None:
        if request.content.model_dump(mode="json") != row.content:
            row.content = request.content.model_dump(mode="json")
            changed = True
    if "archived" in supplied and request.archived is not None:
        value = datetime.now(timezone.utc) if request.archived else None
        if (row.archived_at is None) != (value is None):
            row.archived_at = value
            changed = True
    if changed:
        row.version += 1
        row.updated_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(row)
    return {"data": _plan_payload(row), "meta": None, "errors": None}


@router.delete("/project-plans/{plan_id}")
async def delete_project_plan(plan_id: UUID, db: AsyncSession = Depends(get_db),
                              user_id: UUID = Depends(get_current_user)):
    row = await db.scalar(select(ProjectPlan).where(
        ProjectPlan.id == plan_id, ProjectPlan.user_id == user_id,
    ).with_for_update())
    if row is None:
        raise HTTPException(404, "Project plan not found")
    await _get_visible_prospect(db, user_id, row.prospect_id)
    await db.delete(row)
    await db.commit()
    return {"data": {"deleted": True}, "meta": None, "errors": None}


@router.get("/prospects/{prospect_id}/proposals")
async def list_proposals(prospect_id: UUID, db: AsyncSession = Depends(get_db),
                         user_id: UUID = Depends(get_current_user)):
    _, place = await _get_visible_prospect(db, user_id, prospect_id)
    evidence = await _current_evidence(db, user_id, place)
    rows = (await db.scalars(select(Proposal).where(
        Proposal.user_id == user_id, Proposal.prospect_id == prospect_id,
    ).order_by(Proposal.updated_at.desc(), Proposal.id))).all()
    return {"data": [_proposal_payload(row, evidence) for row in rows], "meta": None, "errors": None}


@router.post("/prospects/{prospect_id}/proposals", status_code=201)
async def create_proposal(prospect_id: UUID, request: ProposalCreate, db: AsyncSession = Depends(get_db),
                          user_id: UUID = Depends(get_current_user)):
    prospect, place = await _get_visible_prospect(db, user_id, prospect_id, lock=True)
    plan = await _checked_plan(db, user_id, prospect_id, request.project_plan_id)
    if plan and plan.regional_pilot_id != prospect.regional_pilot_id:
        raise HTTPException(404, "Project plan not found")
    _calculate_checked(request.pricing)
    evidence = await _current_evidence(db, user_id, place)
    snapshot = evidence["snapshot"]
    row = Proposal(
        user_id=user_id, prospect_id=prospect.id, place_id=place.id,
        project_plan_id=plan.id if plan else None, regional_pilot_id=prospect.regional_pilot_id,
        title=request.title, status=request.status,
        content=request.content.model_dump(mode="json"),
        pricing=request.pricing.model_dump(mode="json"),
        evidence_digest=snapshot["digest"], evidence_refs=snapshot["references"], version=1,
    )
    db.add(row)
    await db.flush()
    db.add(_revision(row, evidence, version=1))
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409, "The proposal could not be saved. Refresh and check its project link.") from exc
    await db.refresh(row)
    return {"data": _proposal_payload(row, evidence), "meta": None, "errors": None}


async def _owned_proposal(db: AsyncSession, user_id: UUID, proposal_id: UUID, *, lock=False):
    query = select(Proposal).where(Proposal.id == proposal_id, Proposal.user_id == user_id)
    if lock:
        query = query.with_for_update()
    row = await db.scalar(query)
    if row is None:
        raise HTTPException(404, "Proposal not found")
    _, place = await _get_visible_prospect(db, user_id, row.prospect_id)
    return row, place


@router.get("/proposals/{proposal_id}")
async def get_proposal(proposal_id: UUID, db: AsyncSession = Depends(get_db),
                       user_id: UUID = Depends(get_current_user)):
    row, place = await _owned_proposal(db, user_id, proposal_id)
    evidence = await _current_evidence(db, user_id, place)
    return {"data": _proposal_payload(row, evidence), "meta": None, "errors": None}


@router.patch("/proposals/{proposal_id}")
async def update_proposal(proposal_id: UUID, request: ProposalPatch, db: AsyncSession = Depends(get_db),
                          user_id: UUID = Depends(get_current_user)):
    row, place = await _owned_proposal(db, user_id, proposal_id, lock=True)
    if row.version != request.version:
        raise HTTPException(409, "Proposal changed elsewhere. Refresh and retry.")
    supplied = request.model_fields_set
    changes: dict[str, Any] = {}
    if "title" in supplied and request.title is not None:
        changes["title"] = request.title
    if "status" in supplied and request.status is not None:
        changes["status"] = request.status
    if "content" in supplied and request.content is not None:
        changes["content"] = request.content.model_dump(mode="json")
    if "pricing" in supplied and request.pricing is not None:
        _calculate_checked(request.pricing)
        changes["pricing"] = request.pricing.model_dump(mode="json")
    if "project_plan_id" in supplied:
        plan = await _checked_plan(db, user_id, row.prospect_id, request.project_plan_id)
        if plan and plan.regional_pilot_id != row.regional_pilot_id:
            raise HTTPException(404, "Project plan not found")
        changes["project_plan_id"] = plan.id if plan else None
    if "archived" in supplied and request.archived is not None:
        changes["archived_at"] = datetime.now(timezone.utc) if request.archived else None
    reviewed_digest = request.reviewed_evidence_digest
    evidence = None
    if reviewed_digest is not None:
        evidence = await _current_evidence(db, user_id, place)
        if reviewed_digest != evidence["snapshot"]["digest"]:
            raise HTTPException(409, "Evidence changed while you were reviewing it. Refresh the workspace and inspect again.")
        changes["evidence_digest"] = reviewed_digest
        changes["evidence_refs"] = evidence["snapshot"]["references"]
    changed = any(getattr(row, field) != value for field, value in changes.items())
    if changed:
        for field, value in changes.items():
            setattr(row, field, value)
        if evidence is None:
            evidence = await _current_evidence(db, user_id, place)
        row.version += 1
        row.updated_at = datetime.now(timezone.utc)
        await db.flush()
        db.add(_revision(row, evidence, version=row.version))
        try:
            await db.commit()
        except IntegrityError as exc:
            await db.rollback()
            raise HTTPException(409, "The proposal could not be saved. Refresh and retry.") from exc
        await db.refresh(row)
    else:
        evidence = await _current_evidence(db, user_id, place)
    return {"data": _proposal_payload(row, evidence), "meta": None, "errors": None}


@router.post("/commercial/pricing-preview")
async def pricing_preview(request: ProposalPricing):
    """Calculate a user-entered quotation without storing or transmitting it."""
    try:
        result = calculate_pricing(request)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"data": result, "meta": None, "errors": None}


@router.post("/proposals/{proposal_id}/duplicate", status_code=201)
async def duplicate_proposal(proposal_id: UUID, db: AsyncSession = Depends(get_db),
                             user_id: UUID = Depends(get_current_user)):
    source, place = await _owned_proposal(db, user_id, proposal_id)
    evidence = await _current_evidence(db, user_id, place)
    duplicate = Proposal(
        user_id=user_id, prospect_id=source.prospect_id, place_id=source.place_id,
        project_plan_id=source.project_plan_id, regional_pilot_id=source.regional_pilot_id,
        title=f"{source.title} (copy)"[:180], status="draft", content=source.content or {},
        pricing=source.pricing or {}, evidence_digest=source.evidence_digest,
        evidence_refs=source.evidence_refs or {}, version=1,
    )
    db.add(duplicate)
    await db.flush()
    db.add(_revision(duplicate, evidence, version=1))
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409, "The proposal could not be duplicated. Refresh and retry.") from exc
    await db.refresh(duplicate)
    return {"data": _proposal_payload(duplicate, evidence), "meta": None, "errors": None}


@router.delete("/proposals/{proposal_id}")
async def delete_proposal(proposal_id: UUID, db: AsyncSession = Depends(get_db),
                          user_id: UUID = Depends(get_current_user)):
    row, _ = await _owned_proposal(db, user_id, proposal_id, lock=True)
    await db.delete(row)
    await db.commit()
    return {"data": {"deleted": True}, "meta": None, "errors": None}


@router.get("/proposals/{proposal_id}/revisions")
async def list_proposal_revisions(proposal_id: UUID, db: AsyncSession = Depends(get_db),
                                  user_id: UUID = Depends(get_current_user)):
    row, place = await _owned_proposal(db, user_id, proposal_id)
    evidence = await _current_evidence(db, user_id, place)
    revisions = (await db.scalars(select(ProposalRevision).where(
        ProposalRevision.proposal_id == row.id, ProposalRevision.user_id == user_id,
    ).order_by(ProposalRevision.version.desc()))).all()
    current = evidence["snapshot"]
    return {"data": [{"id": str(item.id), "version": item.version,
                      "snapshot": item.snapshot, "created_at": item.created_at.isoformat() if item.created_at else None,
                      "historical_evidence_may_be_stale": _historical_evidence_stale(
                          item.snapshot.get("evidence") or {}, item.snapshot.get("evidence_digest", ""), current)}
                     for item in revisions], "meta": None, "errors": None}


@router.get("/proposals/{proposal_id}/revisions/{revision_id}")
async def get_proposal_revision(proposal_id: UUID, revision_id: UUID, db: AsyncSession = Depends(get_db),
                               user_id: UUID = Depends(get_current_user)):
    row, place = await _owned_proposal(db, user_id, proposal_id)
    revision = await db.scalar(select(ProposalRevision).where(
        ProposalRevision.id == revision_id, ProposalRevision.proposal_id == row.id,
        ProposalRevision.user_id == user_id,
    ))
    if revision is None:
        raise HTTPException(404, "Proposal revision not found")
    evidence = await _current_evidence(db, user_id, place)
    return {"data": {"id": str(revision.id), "version": revision.version,
                      "snapshot": revision.snapshot,
                      "historical_evidence_may_be_stale": _historical_evidence_stale(
                          revision.snapshot.get("evidence") or {}, revision.snapshot.get("evidence_digest", ""),
                          evidence["snapshot"])},
            "meta": None, "errors": None}
