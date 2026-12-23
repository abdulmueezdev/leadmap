#!/usr/bin/env python3
"""Validate owner-supplied challenge enrollment metadata without printing case data."""
import argparse
import csv
import ipaddress
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

EXISTING_CHALLENGE = 4
TARGET_TOTAL = (15, 20)
DIMENSIONS = {
    "material_opportunity_candidate", "healthy_website", "existing_booking_ordering",
    "incomplete_audit", "uncertain_identity", "missing_provider_url",
    "minor_technical_issue", "service_category_mismatch",
}
FIELDS = {
    "case_id", "source_provider", "source_record_ref", "source_release",
    "applicable_licenses", "attribution", "source_rights_basis", "rights_confirmation_ref",
    "data_rights_confirmed", "suppression_clear", "category", "location", "challenge_dimension",
    "selection_plan_id", "selection_plan_created_at", "selected_before_predictions", "selected_at",
    "prediction_frozen_at", "website_url",
    "website_url_rights_confirmed", "observation_permission_confirmed", "no_url_reason",
}
APPROVED_LICENSES = {"CDLA-Permissive-2.0", "CC0-1.0"}


def _safe_url(value):
    if not value:
        return True
    try:
        parsed = urlsplit(value)
        scheme = parsed.scheme.lower()
        if scheme not in {"http", "https"} or not parsed.hostname or parsed.username is not None or parsed.password is not None:
            return False
        if parsed.query or parsed.fragment:
            return False
        port = parsed.port
        if port is not None and port != (443 if scheme == "https" else 80):
            return False
        host = parsed.hostname.encode("idna").decode("ascii").casefold().rstrip(".")
        if host in {"localhost", "localhost.localdomain"} or host.endswith((".localhost", ".local", ".internal", ".test", ".example", ".invalid")):
            return False
        try:
            ipaddress.ip_address(host)
            return False
        except ValueError:
            return True
    except (ValueError, UnicodeError):
        return False


def validate_rows(rows):
    rows = list(rows)
    errors = []
    seen_cases = set()
    seen_sources = set()
    dimensions = Counter()
    selection_ordered = []
    for index, row in enumerate(rows, start=2):
        if set(row) != FIELDS:
            errors.append((index, "headers", "template columns differ from the fixed enrollment schema"))
            continue
        case_id = row["case_id"].strip()
        source_ref = row["source_record_ref"].strip()
        if not re.fullmatch(r"challenge-[0-9a-f]{12}", case_id):
            errors.append((index, "case_id", "must be a pseudonymous challenge- plus 12 hex characters"))
        if case_id in seen_cases:
            errors.append((index, "case_id", "duplicate case id"))
        seen_cases.add(case_id)
        if not re.fullmatch(r"source-[0-9a-f]{12}", source_ref):
            errors.append((index, "source_record_ref", "must be a pseudonymous source reference"))
        if source_ref in seen_sources:
            errors.append((index, "source_record_ref", "duplicate source record"))
        seen_sources.add(source_ref)
        if row["source_provider"].strip() not in {"overture_places", "user_authorized"}:
            errors.append((index, "source_provider", "provider is outside the Phase 3D allowlist"))
        licenses = {x.strip() for x in row["applicable_licenses"].split(";") if x.strip()}
        if not licenses:
            errors.append((index, "applicable_licenses", "source license or attested rights basis is required"))
        if row["source_provider"].strip() == "overture_places" and not licenses <= APPROVED_LICENSES:
            errors.append((index, "applicable_licenses", "Overture source/license is not in the approved Phase 3D policy map"))
        if row["source_provider"].strip() == "user_authorized" and row["source_rights_basis"].strip() not in {"owner_attestation", "written_authorization"}:
            errors.append((index, "source_rights_basis", "user-supplied cases require owner attestation or written authorization"))
        for field in ("source_release", "attribution", "rights_confirmation_ref", "category", "location", "selection_plan_id"):
            if not row[field].strip():
                errors.append((index, field, "required before enrollment"))
        if not re.fullmatch(r"rights-[A-Za-z0-9_-]{6,80}", row["rights_confirmation_ref"].strip()):
            errors.append((index, "rights_confirmation_ref", "must be a private confirmation reference, not a credential"))
        if row["data_rights_confirmed"].strip().casefold() != "yes":
            errors.append((index, "data_rights_confirmed", "owner must confirm permitted retention and internal review"))
        if row["suppression_clear"].strip().casefold() != "yes":
            errors.append((index, "suppression_clear", "suppression status must be checked and clear"))
        if row["selected_before_predictions"].strip().casefold() != "yes":
            errors.append((index, "selected_before_predictions", "case selection must predate automated scoring"))
        if row["challenge_dimension"].strip() not in DIMENSIONS:
            errors.append((index, "challenge_dimension", "dimension is outside the frozen challenge sampling frame"))
        else:
            dimensions[row["challenge_dimension"].strip()] += 1
        def parse_timestamp(field, required):
            value = row[field].strip()
            if not value and not required:
                return None
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    raise ValueError
                return parsed
            except ValueError:
                errors.append((index, field, "timestamp must be ISO-8601 with a timezone"))
                return None

        plan_at = parse_timestamp("selection_plan_created_at", True)
        selected_at = parse_timestamp("selected_at", True)
        frozen_at = parse_timestamp("prediction_frozen_at", False)
        if plan_at and selected_at and plan_at > selected_at:
            errors.append((index, "selection_plan_created_at", "selection plan must predate or equal case selection"))
        if selected_at and frozen_at and selected_at >= frozen_at:
            errors.append((index, "prediction_frozen_at", "prediction freeze must follow case selection"))
        if plan_at and selected_at:
            selection_ordered.append(plan_at <= selected_at and (frozen_at is None or selected_at < frozen_at))
        else:
            selection_ordered.append(False)
        url = row["website_url"].strip()
        if url and not _safe_url(url):
            errors.append((index, "website_url", "URL must be a public HTTP(S) address without embedded credentials"))
        if url and row["website_url_rights_confirmed"].strip().casefold() != "yes":
            errors.append((index, "website_url_rights_confirmed", "website observation permission must be confirmed"))
        if url and row["observation_permission_confirmed"].strip().casefold() != "yes":
            errors.append((index, "observation_permission_confirmed", "only explicitly permitted website observations may be retained"))
        if not url and not row["no_url_reason"].strip():
            errors.append((index, "no_url_reason", "record why a website URL is missing"))

    total = EXISTING_CHALLENGE + len(rows)
    missing_dimensions = sorted(DIMENSIONS - dimensions.keys())
    ready = not errors and TARGET_TOTAL[0] <= total <= TARGET_TOTAL[1] and not missing_dimensions
    return {
        "schema_version": 1,
        "existing_challenge_cases": EXISTING_CHALLENGE,
        "new_case_count": len(rows),
        "total_challenge_cases": total,
        "target_total_range": list(TARGET_TOTAL),
        "dimension_counts": dict(sorted(dimensions.items())),
        "missing_challenge_dimensions": missing_dimensions,
        "rights_confirmed_records": sum(row.get("data_rights_confirmed", "").strip().casefold() == "yes" for row in rows),
        "suppression_clear_records": sum(row.get("suppression_clear", "").strip().casefold() == "yes" for row in rows),
        "selection_preceded_prediction_for_all": bool(rows) and all(selection_ordered)
        and all(row.get("selected_before_predictions", "").strip().casefold() == "yes" for row in rows),
        "errors": errors,
        "ready_to_freeze_predictions": ready,
        "contains_case_identifiers_or_urls": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path)
    args = parser.parse_args()
    with args.csv_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if set(reader.fieldnames or []) != FIELDS:
            summary = validate_rows([])
            summary["errors"] = [(1, "headers", "template columns differ from the fixed enrollment schema")]
        else:
            summary = validate_rows(reader)
    # Deliberately omit row numbers and field values: owner source data stays private.
    safe = {**summary, "error_count": len(summary["errors"])}
    safe.pop("errors")
    print(json.dumps(safe, indent=2, sort_keys=True))
    if summary["errors"]:
        raise SystemExit(1)
    if not summary["ready_to_freeze_predictions"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
