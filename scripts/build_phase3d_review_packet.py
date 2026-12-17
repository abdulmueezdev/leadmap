#!/usr/bin/env python3
"""Build a private, offline, high-information Phase 3D owner-review packet.

Only frozen automated decision fields and authorized audit observations are read.
Historical developer review fields are deliberately ignored.
"""
import argparse
import csv
import hashlib
import ipaddress
import json
import os
import re
import tempfile
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
COHORTS = ROOT / "docs/engineering/cohorts/qualification-cohorts-v1.json"
DECISIONS = ROOT / "docs/engineering/evidence/phase3/commercial-accuracy.json"
AUDITS = ROOT / "docs/engineering/evidence/phase3/commercial_serial/result.json"
DEFAULT_OUTPUT = ROOT / "private_review/phase3d/review-queue.json"
DEFAULT_INVENTORY = ROOT / "docs/engineering/evidence/phase3d/review-queue-inventory.json"
DEFAULT_SANITIZED_OUTPUT = ROOT / "docs/engineering/evidence/phase3d/review-queue-sanitized.json"
FROZEN_AT = "2026-12-16T22:53:29Z"
APPROVED_PROVIDER = "overture_places"
APPROVED_LICENSES = {"CDLA-Permissive-2.0", "CC0-1.0"}
QUEUE_SIZE_PER_STRATUM = 4


def _digest(value):
    payload = value if isinstance(value, bytes) else value.encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _case_id(lead_ref, service):
    return "service-case-" + _digest(f"{lead_ref}|{service}")[:12]


def _public_http_url(value):
    if not isinstance(value, str) or len(value) > 2048:
        return None
    try:
        parsed = urlsplit(value)
        scheme = parsed.scheme.lower()
        if scheme not in {"https", "http"} or not parsed.hostname or parsed.username is not None or parsed.password is not None:
            return None
        port = parsed.port
        if port is not None and port != (443 if scheme == "https" else 80):
            return None
        host = parsed.hostname.encode("idna").decode("ascii").casefold().rstrip(".")
        if host in {"localhost", "localhost.localdomain"} or host.endswith((".localhost", ".local", ".internal", ".test", ".example", ".invalid")):
            return None
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None:
            return None
        path = parsed.path or "/"
        if not re.fullmatch(r"/[A-Za-z0-9._~/-]{0,200}", path):
            path = "/"
        # Query strings and fragments may contain tracking, personal, or signed data.
        return f"{scheme}://{host}{path}"
    except (ValueError, UnicodeError):
        return None


def _licensed_record(record):
    licenses = set(record.get("applicable_licenses") or [])
    return record.get("source_provider") == APPROVED_PROVIDER and bool(licenses) and licenses <= APPROVED_LICENSES


def _permitted_pages(audit):
    pages = []
    for page in audit.get("pages") or []:
        url = _public_http_url(page.get("page_url"))
        if page.get("robots_allowed") is not True or not url:
            continue
        pages.append({
            "page_url": url,
            "page_role": page.get("page_role") or "unknown",
            "outcome": page.get("outcome") or "unknown",
            "http_status": page.get("http_status"),
            "observed_at": audit.get("terminal_utc") or audit.get("timestamp_utc"),
            "permission_basis": "robots_allowed_at_observation_time",
        })
    return pages


def _selection_reason(classification, audit, record):
    if classification == "promising":
        return "automated_promising_candidate; not a human positive label"
    if classification == "low_opportunity":
        return "automated_low_opportunity_example; not a human negative label"
    if not audit or not (record.get("website") or "").strip():
        return "missing_or_unavailable_website_data"
    if audit.get("status") == "failed":
        return "incomplete_or_inaccessible_audit"
    if audit.get("status") == "partial":
        return "partial_audit_scope"
    if audit.get("identity_status") == "candidate_uncertain":
        return "uncertain_website_identity"
    return "ambiguous_service_evidence"


def _build_case(decision, record, audit, qualification=None):
    audit = audit or {}
    qualification = qualification or {}
    allowed_pages = _permitted_pages(audit)
    allowed_urls = {p["page_url"] for p in allowed_pages}
    source_findings = audit.get("findings") or []
    findings_by_id = {item.get("id"): item for item in source_findings if isinstance(item, dict)}
    evidence = []
    refs = decision.get("automated_evidence") or []
    for ref in refs:
        finding = findings_by_id.get(ref)
        if finding:
            source_url = _public_http_url(finding.get("source_url"))
            evidence.append({
                "evidence_ref": finding.get("id"),
                "finding_code": finding.get("finding_code"),
                "observation_status": finding.get("observation_status"),
                "confidence": finding.get("confidence"),
                "source_url": source_url if source_url in allowed_urls else None,
                "source_url_permitted": source_url in allowed_urls,
                "measurement_fields": sorted((finding.get("measurement_values") or {}).keys()),
            })
        else:
            evidence.append({"evidence_ref": ref, "finding_code": None,
                             "observation_status": "reference_only", "confidence": None,
                             "source_url": None, "source_url_permitted": False,
                             "measurement_fields": []})
    licenses = sorted(record.get("applicable_licenses") or [])
    classification = decision.get("qualification") or "research_needed"
    return {
        "case_id": _case_id(decision["lead_ref"], decision["service"]),
        "business_case_id": "business-case-" + _digest(decision["lead_ref"])[:12],
        "cohort": decision.get("group"),
        "business_category": record.get("primary_category") or record.get("category") or "",
        "location": ", ".join(part for part in (record.get("city"), record.get("country")) if part),
        "service_proposed": decision.get("service"),
        "source_provenance": {
            "provider": record.get("source_provider"),
            "source_data_version": record.get("source_data_version"),
            "license_ids": licenses,
            "attribution": record.get("attribution") or "",
            "retention_basis": "Previously retained licensed provider record; internal review only.",
        },
        "prediction": {
            "automated_classification": classification,
            "model_version": qualification.get("model_version"),
            "prediction_frozen_at": FROZEN_AT,
            "input_snapshot_digest": audit.get("snapshot_sha256"),
            "qualification_ref": qualification.get("qualification_ref"),
            "evidence_references": [item.get("evidence_ref") for item in evidence],
            "prediction_digest": _digest(json.dumps({
                "case_id": _case_id(decision["lead_ref"], decision["service"]),
                "classification": classification,
                "model_version": qualification.get("model_version"),
                "snapshot_digest": audit.get("snapshot_sha256"),
                "evidence_references": [item.get("evidence_ref") for item in evidence],
                "frozen_at": FROZEN_AT,
            }, sort_keys=True, separators=(",", ":"))),
        },
        "observation_scope": {
            "audit_ref": audit.get("audit_ref"),
            "audit_status": audit.get("status") or "not_audited",
            "audit_timestamp": audit.get("terminal_utc") or audit.get("timestamp_utc"),
            "identity_status": audit.get("identity_status") or "unknown",
            "identity_confidence": audit.get("identity_confidence") or "unknown",
            "failure_stage": audit.get("failure_stage"),
            "failure_code": audit.get("error_code"),
            "pages_attempted": len(audit.get("pages") or []),
            "permitted_pages": allowed_pages,
            "uncertainty": "Only observations inside the recorded audit scope are represented. Recheck the source and suppression status before review; a failed or partial audit does not prove absence.",
        },
        "permitted_source_urls": sorted(allowed_urls),
        "original_evidence": evidence,
        "selection_reason": _selection_reason(classification, audit, record),
        "review_controls": {
            "research_policy_eligible": _licensed_record(record),
            "suppression_status": "owner_recheck_required",
            "metrics_eligible": False,
            "selection_kind": "purposeful_stratified_diagnostic_queue",
        },
        "review": None,
        "review_history": [],
    }


def select_queue(cohort_data, decisions, audit_data, per_stratum=QUEUE_SIZE_PER_STRATUM):
    record_map = {r["lead_ref"]: r for name in ("representative", "challenge") for r in cohort_data.get(name, [])}
    audit_map = {c["lead_ref"]: c for c in audit_data.get("cases", []) if c.get("lead_ref")}
    rows = []
    for d in decisions:
        record = record_map.get(d.get("lead_ref"))
        if not record or not _licensed_record(record):
            continue
        classification = d.get("qualification") or "research_needed"
        if classification not in {"promising", "low_opportunity", "research_needed"}:
            continue
        source_case = audit_map.get(d["lead_ref"], {})
        raw_audit = source_case.get("audit")
        case = _build_case(d, record, raw_audit, source_case.get("qualification"))
        stratum = {"promising": "positive_candidate", "low_opportunity": "negative_example",
                   "research_needed": "ambiguous_example"}[classification]
        case["review_stratum"] = stratum
        rows.append(case)

    selected = []
    for stratum in ("positive_candidate", "negative_example", "ambiguous_example"):
        choices = [r for r in rows if r["review_stratum"] == stratum]
        if stratum == "negative_example":
            # Prefer distinct services first, then fill with distinct businesses.
            by_service = {}
            for case in sorted(choices, key=lambda r: (r["cohort"] != "challenge", r["case_id"])):
                by_service.setdefault(case["service_proposed"], []).append(case)
            diversified = []
            used_business = set()
            for service in sorted(by_service):
                candidate = next((c for c in by_service[service] if c["business_case_id"] not in used_business), None)
                if candidate:
                    diversified.append(candidate)
                    used_business.add(candidate["business_case_id"])
            for case in sorted(choices, key=lambda r: (r["cohort"] != "challenge", r["case_id"])):
                if case["business_case_id"] not in used_business:
                    diversified.append(case)
                    used_business.add(case["business_case_id"])
            choices = diversified
        elif stratum == "ambiguous_example":
            # Cover missing data, failed, partial, and uncertain-identity scopes before filling.
            signatures = ("missing_or_unavailable_website_data", "incomplete_or_inaccessible_audit",
                         "partial_audit_scope", "uncertain_website_identity")
            diverse = []
            used_business = set()
            for signature in signatures:
                match = next((c for c in sorted(choices, key=lambda r: (r["cohort"] != "challenge", r["case_id"]))
                              if c["selection_reason"] == signature and c["business_case_id"] not in used_business), None)
                if match:
                    diverse.append(match)
                    used_business.add(match["business_case_id"])
            for case in sorted(choices, key=lambda r: (r["cohort"] != "challenge", r["case_id"])):
                if case["business_case_id"] not in used_business:
                    diverse.append(case)
                    used_business.add(case["business_case_id"])
            choices = diverse
        else:
            choices.sort(key=lambda r: (r["cohort"] != "challenge", r["case_id"]))
        selected.extend(choices[:per_stratum])

    ids = [r["case_id"] for r in selected]
    if len(ids) != len(set(ids)):
        raise ValueError("review queue contains duplicate case decisions")
    selected.sort(key=lambda r: (r["review_stratum"], r["cohort"], r["case_id"]))
    return selected


def build_packet(cohorts, decisions, audits, packet_id="phase3d-high-information-v1", per_stratum=QUEUE_SIZE_PER_STRATUM):
    cases = select_queue(cohorts, decisions, audits, per_stratum)
    if len(cases) == 0:
        raise ValueError("no cases passed source-provider and license policy checks")
    return {
        "schema_version": 1,
        "packet_id": packet_id,
        "evaluation_id": str(uuid.uuid4()),
        "record_kind": "real_historical_review_packet",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "purpose": "Purposeful high-information review queue; descriptive only, not a representative accuracy sample.",
        "metrics_eligible": False,
        "owner_only": True,
        "privacy_notice": "This private local packet contains public website URLs. Do not commit completed labels, reviewer notes, names, contact values, or this packet to the public repository.",
        "case_records": cases,
    }


def inventory_for(packet):
    cases = packet["case_records"]
    reviews = [case["review"] for case in cases if isinstance(case.get("review"), dict)]
    return {
        "schema_version": 1,
        "packet_id": packet["packet_id"],
        "record_kind": "sanitized_evidence_inventory",
        "selection_method": "purposeful_stratified_diagnostic_queue",
        "selection_strata": dict(sorted(Counter(c["review_stratum"] for c in cases).items())),
        "cohort_counts": dict(sorted(Counter(c["cohort"] for c in cases).items())),
        "prediction_class_counts": dict(sorted(Counter(c["prediction"]["automated_classification"] for c in cases).items())),
        "selected_case_count": len(cases),
        "permitted_source_url_count": sum(len(c["permitted_source_urls"]) for c in cases),
        "cases_with_original_evidence": sum(bool(c["original_evidence"]) for c in cases),
        "completed_human_reviews": len(reviews),
        "independent_labels": sum(review.get("reviewer_role") in {"owner", "independent_reviewer"} for review in reviews),
        "metrics_eligible": False,
        "source_urls_or_reviewer_notes_in_inventory": False,
        "production_credentials_required": False,
    }


def sanitized_packet(packet):
    public = json.loads(json.dumps(packet))
    public["record_kind"] = "sanitized_owner_review_packet"
    public["owner_only"] = False
    public.pop("evaluation_id", None)
    public["privacy_notice"] = "Source URLs, reviewer notes, business names, contact values, raw provider identifiers, internal references, and precise city are not included. Evidence references are replaced with local sequence labels. This purposeful queue is not metric-eligible."
    for case in public["case_records"]:
        # Reviewer identity, rationale, labels, and edit history remain private.
        case["review"] = None
        case["review_history"] = []
        location = case.get("location") or ""
        case["location"] = location.rsplit(", ", 1)[-1] if ", " in location else "Location withheld"
        case.pop("business_case_id", None)
        pages = case["observation_scope"].get("permitted_pages") or []
        case["observation_scope"]["permitted_page_count"] = len(pages)
        case["observation_scope"].pop("audit_ref", None)
        for page in pages:
            page.pop("page_url", None)
        case["prediction"].pop("qualification_ref", None)
        evidence_refs = case["prediction"].get("evidence_references") or []
        public_refs = {ref: f"evidence-{index:03d}" for index, ref in enumerate(evidence_refs, start=1)}
        case["prediction"]["evidence_references"] = [public_refs[ref] for ref in evidence_refs]
        case["permitted_source_url_count"] = len(case.get("permitted_source_urls") or [])
        case.pop("permitted_source_urls", None)
        for item in case.get("original_evidence") or []:
            item.pop("source_url", None)
            if item.get("evidence_ref") in public_refs:
                item["evidence_ref"] = public_refs[item["evidence_ref"]]
    return public


def write_private(packet, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(path.parent, 0o700)

    def freeze_signature(value):
        rows = []
        for case in value.get("case_records", []):
            rows.append({
                "case_id": case.get("case_id"),
                "business_case_id": case.get("business_case_id"),
                "cohort": case.get("cohort"),
                "service_proposed": case.get("service_proposed"),
                "source_provenance": case.get("source_provenance"),
                "prediction": case.get("prediction"),
                "observation_scope": case.get("observation_scope"),
                "permitted_source_urls": case.get("permitted_source_urls"),
                "review_controls": case.get("review_controls"),
            })
        return _digest(json.dumps(rows, sort_keys=True, separators=(",", ":")))

    def write_exclusive(target, contents):
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        descriptor = os.open(target, flags, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            os.fchmod(handle.fileno(), 0o600)
            handle.write(contents)
            handle.flush()
            os.fsync(handle.fileno())

    if path.exists():
        existing_bytes = path.read_bytes()
        try:
            existing = json.loads(existing_bytes)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("existing private review packet is unreadable; refusing to overwrite it") from exc
        if existing.get("schema_version") != 1 or not isinstance(existing.get("case_records"), list):
            raise ValueError("existing private review packet has an unsupported schema; refusing to overwrite it")
        if freeze_signature(existing) == freeze_signature(packet):
            packet["evaluation_id"] = existing.get("evaluation_id") or existing.get("packet_id") or packet["evaluation_id"]
            prior_cases = {case.get("case_id"): case for case in existing["case_records"]}
            for case in packet["case_records"]:
                prior = prior_cases.get(case.get("case_id"))
                if prior:
                    case["review"] = prior.get("review")
                    case["review_history"] = prior.get("review_history") or []
        else:
            archive_id = _digest(existing_bytes)[:12]
            archive = path.with_name(f"{path.stem}.archive.{archive_id}{path.suffix}")
            if not archive.exists():
                write_exclusive(archive, existing_bytes)

    contents = (json.dumps(packet, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            os.fchmod(handle.fileno(), 0o600)
            handle.write(contents)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_name, path)
        os.chmod(path, 0o600)
    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--inventory", type=Path, default=DEFAULT_INVENTORY)
    parser.add_argument("--sanitized-output", type=Path, default=DEFAULT_SANITIZED_OUTPUT)
    parser.add_argument("--per-stratum", type=int, default=QUEUE_SIZE_PER_STRATUM)
    args = parser.parse_args()
    cohorts = json.loads(COHORTS.read_text(encoding="utf-8"))
    decision_data = json.loads(DECISIONS.read_text(encoding="utf-8"))
    audit_data = json.loads(AUDITS.read_text(encoding="utf-8"))
    packet = build_packet(cohorts, decision_data["decisions"], audit_data, per_stratum=args.per_stratum)
    write_private(packet, args.output)
    args.inventory.parent.mkdir(parents=True, exist_ok=True)
    args.inventory.write_text(json.dumps(inventory_for(packet), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    args.sanitized_output.parent.mkdir(parents=True, exist_ok=True)
    args.sanitized_output.write_text(json.dumps(sanitized_packet(packet), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Private owner review packet: {len(packet['case_records'])} cases; URLs and case rows were not printed.")
    print(f"Sanitized evidence inventory: {args.inventory.relative_to(ROOT) if args.inventory.is_relative_to(ROOT) else args.inventory}")


if __name__ == "__main__":
    main()
