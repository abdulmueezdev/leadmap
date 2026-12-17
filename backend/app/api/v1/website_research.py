"""Tenant-scoped, append-only website research with explicit evidence authority."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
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
STRONG_ASSOCIATIONS = {"provider_supplied", "verified_official"}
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
        "user_attested_corroboration", "user_supplied", "awaiting_verification",
        "not_found_within_scope", "unknown", "user_attested_absence", "social_profile_only", "contradicted",
    ]
    candidate_website_url: str | None = Field(default=None, max_length=2048)
    search_scope: str = Field(min_length=10, max_length=500)
    sources_checked: list[str] = Field(default_factory=list, max_length=10)
    verification_method: Literal[
        "manual_web_search", "direct_business_confirmation", "official_social_profile", "other"
    ]
    rationale: str = Field(min_length=12, max_length=500)
    remaining_uncertainty: str = Field(min_length=3, max_length=500)
    checked_at: datetime | None = None
    replace_current_association: bool = False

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
        normalized = [_url(value) for value in values if value.strip()]
        return list(dict.fromkeys(normalized))

    @field_validator("checked_at")
    @classmethod
    def validate_checked_at(cls, value):
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Observation time must include a timezone")
        value = value.astimezone(timezone.utc)
        if value > datetime.now(timezone.utc) + timedelta(minutes=5):
            raise ValueError("Observation time cannot be in the future")
        return value.replace(tzinfo=None)

    @model_validator(mode="after")
    def validate_evidence(self):
        if self.status in {"user_attested_corroboration", "contradicted"}:
            if not self.candidate_website_url or not self.sources_checked:
                raise ValueError("This attestation requires a candidate URL and source references")
        if self.status == "user_attested_corroboration" and self.verification_method == "official_social_profile":
            raise ValueError("A social profile cannot independently establish an official website")
        if self.status in {"user_supplied", "awaiting_verification"} and not self.candidate_website_url:
            raise ValueError("A user-supplied website requires a candidate URL")
        if self.status == "user_attested_absence":
            if self.candidate_website_url or self.verification_method != "direct_business_confirmation":
                raise ValueError("A no-website attestation requires direct business confirmation and no candidate URL")
        if self.status == "social_profile_only":
            if not self.candidate_website_url or not _social(self.candidate_website_url):
                raise ValueError("Social-only status requires a recognized public social profile URL")
        if self.replace_current_association and self.status not in {
            "user_attested_corroboration", "user_supplied", "awaiting_verification", "user_attested_absence"
        }:
            raise ValueError("A limited search or contradiction cannot replace the canonical association")
        return self


def _payload(row: WebsiteInvestigation) -> dict:
    return {
        "id": str(row.id), "place_id": str(row.place_id), "status": row.status,
        "authority": "user_attested", "canonical_effect": row.canonical_effect,
        "candidate_website_url": row.candidate_website_url, "search_scope": row.search_scope,
        "prior_website_url": row.prior_website_url,
        "prior_association_status": row.prior_association_status,
        "replacement_authorized_by_actor": row.replacement_authorized_by_actor,
        "sources_checked": row.sources_checked or [], "verification_method": row.verification_method,
        "rationale": row.rationale, "remaining_uncertainty": row.remaining_uncertainty,
        "checked_at": row.checked_at.isoformat() + "Z", "created_at": row.created_at.isoformat() + "Z",
        "actor": str(row.user_id), "actor_type": "authenticated_user",
    }


@router.get("/leads/{place_id}/website-investigations")
async def list_investigations(place_id: UUID, db: AsyncSession = Depends(get_db),
                              user_id: UUID = Depends(get_current_user)):
    place = await db.scalar(select(Place).where(Place.id == place_id, Place.user_id == user_id))
    if not place or not can_analyze(place.source_provider, place.license_id, place.source_provenance):
        raise HTTPException(status_code=404, detail="Lead not found")
    rows = (await db.scalars(select(WebsiteInvestigation).where(
        WebsiteInvestigation.place_id == place_id, WebsiteInvestigation.user_id == user_id,
    ).order_by(WebsiteInvestigation.created_at.desc(), WebsiteInvestigation.id.desc()).limit(50))).all()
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

    now = datetime.utcnow()
    checked = request.checked_at or now
    latest = await db.scalar(select(WebsiteInvestigation).where(
        WebsiteInvestigation.place_id == place_id, WebsiteInvestigation.user_id == user_id,
    ).order_by(WebsiteInvestigation.created_at.desc(), WebsiteInvestigation.id.desc()).limit(1))
    prior_url = place.website
    prior_status = place.website_association_status
    prior_evidence = place.website_identity_evidence or {}
    candidate_claim = request.status in {"user_attested_corroboration", "user_supplied", "awaiting_verification"}
    replacement_target = request.candidate_website_url != prior_url or request.status == "user_attested_absence"
    strong = prior_status in STRONG_ASSOCIATIONS
    historical = bool(
        checked < now - timedelta(days=180)
        or (latest and checked < latest.checked_at)
        or (place.website_associated_at and checked < place.website_associated_at)
    )
    explicit_replacement = bool(
        request.replace_current_association and not historical and strong
        and (candidate_claim or request.status == "user_attested_absence")
        and replacement_target
    )
    effect = "historical_only" if historical else "no_canonical_change"
    if not historical and request.status == "contradicted":
        effect = "conflict_recorded"
    elif not historical and request.status == "user_attested_absence" and prior_url:
        effect = "conflict_recorded"
    elif explicit_replacement:
        effect = "replacement_applied"
    elif not historical and candidate_claim and request.candidate_website_url:
        if not strong and request.candidate_website_url != prior_url:
            effect = "candidate_attached"

    row = WebsiteInvestigation(
        user_id=user_id, place_id=place_id, status=request.status, canonical_effect=effect,
        prior_website_url=prior_url, prior_association_status=prior_status,
        prior_identity_evidence=prior_evidence,
        replacement_authorized_by_actor=explicit_replacement,
        candidate_website_url=request.candidate_website_url, search_scope=request.search_scope,
        sources_checked=request.sources_checked, verification_method=request.verification_method,
        rationale=request.rationale, remaining_uncertainty=request.remaining_uncertainty,
        checked_at=checked,
    )
    db.add(row)
    if effect in {"candidate_attached", "replacement_applied"}:
        if request.status == "user_attested_absence":
            place.website = None
            place.website_status = "unknown"
            place.website_source = None
            place.website_association_status = "unavailable"
            place.website_identity_evidence = {"authority": "user_attested_absence"}
        else:
            place.website = request.candidate_website_url
            place.website_status = "present"
            place.website_source = "user"
            place.website_association_status = "user_supplied"
            place.website_identity_evidence = {"authority": "user_attested_candidate"}
        place.website_associated_at = now
        place.website_inspected_at = None
    await db.commit()
    await db.refresh(row)
    return {"data": _payload(row), "meta": None, "errors": None}
