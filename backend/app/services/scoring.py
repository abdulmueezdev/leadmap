"""Deterministic, explainable lead scoring for a fixed rule snapshot."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.all_models import EnrichmentResult, LeadScore, Place, RuleSet, SearchSession, search_session_places
from app.services.data_policy import can_analyze

_UNKNOWN = object()


def _get(rule: Any, key: str, default: Any = None) -> Any:
    return rule.get(key, default) if isinstance(rule, dict) else getattr(rule, key, default)


def _value_for(field: str, place: Place, enrichment: EnrichmentResult | None) -> Any:
    if field in {"rating", "user_ratings_total", "review_count"}:
        value = place.rating if field == "rating" else place.user_ratings_total
        return value if value is not None else _UNKNOWN
    if field == "website":
        status = getattr(place, "website_status", None)
        if status == "absent":
            return None
        if status == "present" and getattr(place, "website", None):
            return place.website
        if status is None and getattr(place, "website", None):
            return place.website
        return _UNKNOWN
    if field in {"phone", "city", "name", "place_types"}:
        return getattr(place, field, None)
    if field in {"has_contact_form", "has_booking_link", "has_viewport_meta", "is_live", "cms_detected"}:
        if enrichment is None or not enrichment.success:
            return _UNKNOWN
        return getattr(enrichment, field, None)
    return _UNKNOWN


def _matches(rule: Any, place: Place, enrichment: EnrichmentResult | None) -> tuple[bool, Any]:
    if not bool(_get(rule, "is_enabled", True)):
        return False, _UNKNOWN
    actual = _value_for(str(_get(rule, "field", "")), place, enrichment)
    operator = str(_get(rule, "operator", ""))
    if actual is _UNKNOWN:
        return False, actual

    if operator == "is_null":
        return actual is None, actual
    if operator in {"is_not_null", "not_null"}:
        return actual is not None, actual
    if actual is None:
        return False, actual
    expected = _get(rule, "value")
    try:
        if operator == "less_than":
            return float(actual) < float(expected), actual
        if operator == "less_than_or_equal":
            return float(actual) <= float(expected), actual
        if operator == "greater_than":
            return float(actual) > float(expected), actual
        if operator == "greater_than_or_equal":
            return float(actual) >= float(expected), actual
    except (ValueError, TypeError):
        return False, actual
    if operator in {"equals", "equal", "is"}:
        return str(actual).casefold() == str(expected).casefold(), actual
    if operator == "contains_any":
        expected_values = {part.strip().casefold() for part in str(expected or "").split(",") if part.strip()}
        actual_values = actual if isinstance(actual, (list, tuple, set)) else [actual]
        return bool(expected_values.intersection(str(value).casefold() for value in actual_values)), actual
    if operator == "contains":
        return str(expected or "").casefold() in str(actual).casefold(), actual
    return False, actual


async def score_place(db: AsyncSession, place: Place, rule_set: Any) -> LeadScore:
    enrichment = await db.scalar(
        select(EnrichmentResult).where(EnrichmentResult.place_id == place.id)
    )
    rules = list(_get(rule_set, "rules", []) or [])
    enabled_rules = [rule for rule in rules if bool(_get(rule, "is_enabled", True))]
    max_possible = sum(max(0, int(_get(rule, "weight", 0) or 0)) for rule in enabled_rules)
    raw_score = 0
    fired_rules = []
    for rule in enabled_rules:
        matched, actual = _matches(rule, place, enrichment)
        weight = max(0, int(_get(rule, "weight", 0) or 0))
        if matched and weight:
            raw_score += weight
            fired_rules.append({
                "rule_id": str(_get(rule, "id", "")),
                "name": str(_get(rule, "name", "")),
                "field": str(_get(rule, "field", "")),
                "operator": str(_get(rule, "operator", "")),
                "expected": _get(rule, "value"),
                "observed": actual,
                "weight": weight,
            })

    normalized = round(raw_score * 100 / max_possible) if max_possible else 0
    rule_set_id = _get(rule_set, "id")
    normalized = max(0, min(100, normalized))
    if hasattr(db, "get_bind"):
        values = {
            "place_id": place.id,
            "rule_set_id": rule_set_id,
            "raw_score": raw_score,
            "normalized_score": normalized,
            "max_possible": max_possible,
            "fired_rules": fired_rules,
        }
        statement = pg_insert(LeadScore).values(**values).on_conflict_do_update(
            index_elements=[LeadScore.place_id, LeadScore.rule_set_id],
            set_={key: value for key, value in values.items() if key not in {"place_id", "rule_set_id"}},
        )
        await db.execute(statement)
        record = await db.scalar(
            select(LeadScore).where(LeadScore.place_id == place.id, LeadScore.rule_set_id == rule_set_id)
        )
        if record is None:
            raise RuntimeError("Scoring upsert did not return a persisted record")
        return record

    # Small protocol fakes used in unit tests implement scalar/add only.
    record = await db.scalar(
        select(LeadScore).where(LeadScore.place_id == place.id, LeadScore.rule_set_id == rule_set_id)
    )
    if record is None:
        record = LeadScore(place_id=place.id, rule_set_id=rule_set_id)
        db.add(record)
    record.raw_score = raw_score
    record.normalized_score = normalized
    record.max_possible = max_possible
    record.fired_rules = fired_rules
    return record


async def score_places_for_session(db: AsyncSession, session_id: str) -> int:
    session = await db.get(SearchSession, session_id)
    if not session or not session.rule_set_id or not session.rule_snapshot:
        return 0
    places = (await db.execute(
        select(Place)
        .join(search_session_places, search_session_places.c.place_id == Place.id)
        .where(search_session_places.c.session_id == session.id, Place.user_id == session.user_id)
        .where(Place.analysis_allowed.is_(True))
    )).scalars().all()
    snapshot = SimpleNamespace(id=session.rule_set_id, rules=session.rule_snapshot)
    for place in places:
        if not can_analyze(place.source_provider, place.license_id, place.source_provenance):
            continue
        await score_place(db, place, snapshot)
    await db.commit()
    return len(places)
