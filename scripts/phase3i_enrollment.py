"""Pre-score, write-once enrollment controls for the Phase 3I study.

Enrollment contains pseudonymous references and study attributes only. Raw
provider identifiers and candidate URLs belong in the separate owner-only case
map created by the live preparation command.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import stat
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable


SERVICE = "new_website_development"
CATEGORY = "restaurants"
LOCATION = "lahore_pk"
PROVIDER = "overture_places"
RELEASE = "2026-11-18.0"
REPRESENTATIVE_SIZE = 30
REPRESENTATIVE_UNKNOWN_WEBSITE = 21
REPRESENTATIVE_PRESENT_WEBSITE = 9
CHALLENGE_SIZE = 20
CHALLENGE_DIMENSIONS = (
    "material_opportunity_candidate",
    "healthy_website",
    "existing_booking_or_ordering",
    "incomplete_audit",
    "uncertain_identity",
    "missing_provider_url",
    "minor_technical_issue",
    "service_category_mismatch",
)
LICENSES = {"CDLA-Permissive-2.0", "CC0-1.0"}
HEX_64 = re.compile(r"^[0-9a-f]{64}$")
CASE_ID = re.compile(r"^case-[0-9a-f]{32}$")
ENROLLMENT_FIELDS = {
    "case_id", "cohort", "service", "category", "location_id", "source_provider",
    "source_record_ref", "source_release", "applicable_licenses", "attribution",
    "source_rights_confirmed", "rights_confirmation_ref", "study_authorized",
    "study_authorization_ref", "suppression_clear", "suppression_clearance_ref",
    "selection_plan_id", "selection_plan_created_at", "selected_at",
    "enrollment_frozen_at", "website_field_status", "phone_available",
    "provider_confidence_band", "metrics_eligible",
}


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha256(value: Any) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def utc_now() -> str:
    return datetime.now().astimezone().isoformat(timespec="microseconds")


def _timestamp(value: Any, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} is required")
    try:
        result = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be an ISO timestamp") from exc
    if result.tzinfo is None:
        raise ValueError(f"{field} must include a timezone")
    return result


def confidence_band(value: float | None) -> str:
    if value is None:
        return "missing"
    if value < 0.75:
        return "low"
    if value < 0.90:
        return "medium"
    return "high"


def pseudonym(secret: bytes, namespace: str, value: str) -> str:
    if len(secret) < 32 or namespace not in {"case", "source"} or not value:
        raise ValueError("pseudonym input is invalid")
    digest = hmac.new(secret, f"{namespace}:{value}".encode("utf-8"), hashlib.sha256).hexdigest()
    return f"case-{digest[:32]}" if namespace == "case" else digest


def _rank(seed: bytes, value: str) -> bytes:
    return hmac.new(seed, value.encode("utf-8"), hashlib.sha256).digest()


def _apportion(groups: dict[tuple[Any, ...], list[dict[str, Any]]], target: int,
               seed: bytes, label: str) -> dict[tuple[Any, ...], int]:
    total = sum(len(rows) for rows in groups.values())
    if target < 0 or total < target:
        raise ValueError("stratum population is smaller than the predeclared sample")
    if not total:
        raise ValueError("stratum population is empty")
    allocations: dict[tuple[Any, ...], int] = {}
    remainders: list[tuple[int, bytes, tuple[Any, ...]]] = []
    allocated = 0
    for key, rows in groups.items():
        numerator = target * len(rows)
        floor, remainder = divmod(numerator, total)
        allocations[key] = floor
        allocated += floor
        remainders.append((remainder, _rank(seed, f"{label}:{key!r}"), key))
    remainders.sort(key=lambda row: (-row[0], row[1]))
    for _, _, key in remainders[:target - allocated]:
        allocations[key] += 1
    return allocations


def _sample_strata(records: Iterable[dict[str, Any]], target: int, seed: bytes,
                   label: str) -> list[dict[str, Any]]:
    groups: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        website = record.get("website_field_status")
        phone = record.get("phone_available")
        confidence = record.get("provider_confidence_band")
        if website not in {"unknown", "present"} or type(phone) is not bool or confidence not in {
            "low", "medium", "high", "missing",
        }:
            raise ValueError("candidate sampling attributes are invalid")
        groups[(website, phone, confidence)].append(record)
    allocations = _apportion(groups, target, seed, label)
    chosen: list[dict[str, Any]] = []
    for key, rows in groups.items():
        rows = sorted(rows, key=lambda row: _rank(seed, f"{label}:{key!r}:{row['case_id']}"))
        chosen.extend(rows[:allocations[key]])
    return sorted(chosen, key=lambda row: _rank(seed, f"{label}:selected:{row['case_id']}"))


def select_cohorts(candidates: list[dict[str, Any]], seed_hex: str,
                   challenge_size: int = CHALLENGE_SIZE) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Select the fixed representative frame, then a disjoint balanced challenge cohort."""
    if not isinstance(seed_hex, str) or not HEX_64.fullmatch(seed_hex):
        raise ValueError("sampling seed must be 32 random bytes encoded as lowercase hex")
    seed = bytes.fromhex(seed_hex)
    if challenge_size != CHALLENGE_SIZE:
        raise ValueError("Phase 3I challenge size is fixed at 20")
    case_ids = [row.get("case_id") for row in candidates]
    if any(not isinstance(value, str) or not CASE_ID.fullmatch(value) for value in case_ids):
        raise ValueError("candidate pseudonyms are invalid")
    if len(set(case_ids)) != len(case_ids):
        raise ValueError("candidate pseudonyms must be unique")
    for row in candidates:
        if any(row.get(field) is not True for field in (
            "source_rights_confirmed", "study_authorized", "suppression_clear",
        )):
            raise ValueError("only rights-authorized, unsuppressed study candidates may be sampled")
        if row.get("source_provider") != PROVIDER or row.get("source_release") != RELEASE:
            raise ValueError("candidate source is outside the approved pinned provider release")
    unknown = [row for row in candidates if row.get("website_field_status") == "unknown"]
    present = [row for row in candidates if row.get("website_field_status") == "present"]
    if len(unknown) < REPRESENTATIVE_UNKNOWN_WEBSITE or len(present) < REPRESENTATIVE_PRESENT_WEBSITE:
        raise ValueError("representative website-field quotas are not available")
    representative = (
        _sample_strata(unknown, REPRESENTATIVE_UNKNOWN_WEBSITE, seed, "representative:unknown")
        + _sample_strata(present, REPRESENTATIVE_PRESENT_WEBSITE, seed, "representative:present")
    )
    representative_ids = {row["case_id"] for row in representative}
    remainder = [row for row in candidates if row["case_id"] not in representative_ids]
    challenge = _sample_strata(remainder, CHALLENGE_SIZE, seed, "challenge")
    if len(representative) != REPRESENTATIVE_SIZE or len(challenge) != CHALLENGE_SIZE:
        raise ValueError("predeclared cohort sizes were not met")
    if representative_ids.intersection(row["case_id"] for row in challenge):
        raise ValueError("representative and challenge cohorts overlap")
    return representative, challenge


def freeze_enrollment(document: dict[str, Any]) -> dict[str, Any]:
    expected = {
        "schema_version", "manifest_id", "selection_plan_id", "selection_plan_created_at",
        "selected_at", "enrollment_frozen_at", "service", "category", "location_id",
        "source_provider", "source_release", "sampling_seed", "sampling_seed_sha256",
        "challenge_dimensions_in_scope", "cases",
    }
    if not isinstance(document, dict) or set(document) != expected:
        raise ValueError("Enrollment must use the fixed pre-score schema")
    if document["schema_version"] != 1:
        raise ValueError("Unsupported enrollment schema")
    for field, allowed in (("service", SERVICE), ("category", CATEGORY),
                           ("location_id", LOCATION), ("source_provider", PROVIDER),
                           ("source_release", RELEASE)):
        if document[field] != allowed:
            raise ValueError(f"{field} is outside the owner-approved sampling frame")
    for field in ("manifest_id", "selection_plan_id"):
        if not isinstance(document[field], str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{7,79}", document[field]):
            raise ValueError(f"{field} is invalid")
    if ".." in document["manifest_id"] or ".." in document["selection_plan_id"]:
        raise ValueError("Enrollment identifiers are invalid")
    seed = document["sampling_seed"]
    if not isinstance(seed, str) or not HEX_64.fullmatch(seed):
        raise ValueError("sampling_seed must be a private 32-byte hex value")
    if document["sampling_seed_sha256"] != hashlib.sha256(bytes.fromhex(seed)).hexdigest():
        raise ValueError("sampling seed commitment does not match")
    dimensions = document["challenge_dimensions_in_scope"]
    if dimensions != list(CHALLENGE_DIMENSIONS):
        raise ValueError("Challenge dimensions must match the predeclared Phase 3I frame")
    plan_at = _timestamp(document["selection_plan_created_at"], "selection_plan_created_at")
    selected_at = _timestamp(document["selected_at"], "selected_at")
    frozen_at = _timestamp(document["enrollment_frozen_at"], "enrollment_frozen_at")
    if not plan_at < selected_at < frozen_at:
        raise ValueError("The selection plan, selection, and enrollment freeze must be ordered")
    cases = document["cases"]
    if not isinstance(cases, list) or len(cases) != REPRESENTATIVE_SIZE + CHALLENGE_SIZE:
        raise ValueError("The enrollment must contain exactly 30 representative and 20 challenge cases")
    seen: set[str] = set()
    cohorts: dict[str, list[dict[str, Any]]] = {"representative": [], "challenge": []}
    for case in cases:
        if not isinstance(case, dict) or set(case) != ENROLLMENT_FIELDS:
            raise ValueError("Each enrolled case must use the fixed PII-minimized schema")
        if not isinstance(case["case_id"], str) or not CASE_ID.fullmatch(case["case_id"]):
            raise ValueError("case_id must be an opaque pseudonym")
        if case["case_id"] in seen:
            raise ValueError("Case pseudonyms must be unique")
        seen.add(case["case_id"])
        cohort = case["cohort"]
        if cohort not in cohorts:
            raise ValueError("cohort must be representative or challenge")
        cohorts[cohort].append(case)
        if any(case.get(field) is not True for field in (
            "source_rights_confirmed", "study_authorized", "suppression_clear", "metrics_eligible",
        )):
            raise ValueError("Rights, study authorization, suppression, and eligibility must be verified")
        for field in ("service", "category", "location_id", "source_provider", "source_release",
                      "source_record_ref", "attribution", "rights_confirmation_ref",
                      "study_authorization_ref", "suppression_clearance_ref", "selection_plan_id"):
            if not isinstance(case[field], str) or not case[field].strip():
                raise ValueError(f"{field} is required")
        if not HEX_64.fullmatch(case["source_record_ref"]):
            raise ValueError("source_record_ref must be a pseudonymous SHA-256 HMAC")
        if (case["service"], case["category"], case["location_id"], case["source_provider"],
                case["source_release"], case["selection_plan_id"]) != (
                SERVICE, CATEGORY, LOCATION, PROVIDER, RELEASE, document["selection_plan_id"]):
            raise ValueError("Case does not match the frozen service, category, location, provider, or plan")
        licenses = case["applicable_licenses"]
        if not isinstance(licenses, list) or not licenses or not set(licenses) <= LICENSES:
            raise ValueError("Case licenses are outside the approved source policy")
        if licenses != sorted(set(licenses)):
            raise ValueError("Case licenses must be unique and canonical")
        if case["website_field_status"] not in {"unknown", "present"}:
            raise ValueError("Unknown provider website status must not be converted into absence")
        if type(case["phone_available"]) is not bool:
            raise ValueError("phone_available must be boolean and contain no phone value")
        if case["provider_confidence_band"] not in {"low", "medium", "high", "missing"}:
            raise ValueError("provider_confidence_band is invalid")
        if (_timestamp(case["selection_plan_created_at"], "case selection plan time") != plan_at
                or _timestamp(case["selected_at"], "case selection time") != selected_at
                or _timestamp(case["enrollment_frozen_at"], "case enrollment time") != frozen_at):
            raise ValueError("Every case must reference the same frozen selection and enrollment times")
    rep = cohorts["representative"]
    challenge = cohorts["challenge"]
    if len(rep) != REPRESENTATIVE_SIZE or len(challenge) != CHALLENGE_SIZE:
        raise ValueError("The cohort sizes do not match the predeclared targets")
    if sum(case["website_field_status"] == "unknown" for case in rep) != REPRESENTATIVE_UNKNOWN_WEBSITE:
        raise ValueError("The representative cohort must contain exactly 21 unknown website fields")
    if sum(case["website_field_status"] == "present" for case in rep) != REPRESENTATIVE_PRESENT_WEBSITE:
        raise ValueError("The representative cohort must contain exactly 9 present website fields")
    cases = sorted(cases, key=lambda case: (case["cohort"], case["case_id"]))
    payload = {**document, "cases": cases, "case_count": len(cases)}
    payload.pop("enrollment_sha256", None)
    payload["enrollment_sha256"] = sha256(payload)
    return payload


def validate_enrollment(manifest: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(manifest, dict):
        raise ValueError("Enrollment manifest must be an object")
    required = {
        "schema_version", "manifest_id", "selection_plan_id", "selection_plan_created_at",
        "selected_at", "enrollment_frozen_at", "service", "category", "location_id",
        "source_provider", "source_release", "sampling_seed", "sampling_seed_sha256",
        "challenge_dimensions_in_scope", "cases", "case_count", "enrollment_sha256",
    }
    if set(manifest) != required:
        raise ValueError("Frozen enrollment manifest schema is invalid")
    checksum = manifest["enrollment_sha256"]
    payload = dict(manifest)
    del payload["enrollment_sha256"]
    if not isinstance(checksum, str) or not HEX_64.fullmatch(checksum) or sha256(payload) != checksum:
        raise ValueError("Enrollment manifest checksum does not match")
    raw = {key: manifest[key] for key in required if key not in {"case_count", "enrollment_sha256"}}
    expected = freeze_enrollment(raw)
    if expected != manifest:
        raise ValueError("Frozen enrollment manifest is not canonical")
    return manifest


def validate_predictions_against_enrollment(enrollment: dict[str, Any], predictions: dict[str, Any]) -> None:
    """Require an exact, post-enrollment prediction case set before label review."""
    enrollment = validate_enrollment(enrollment)
    from scripts.commercial_manifest import validate_manifest

    predictions = validate_manifest(predictions)
    if predictions["manifest_frozen_at"] <= enrollment["enrollment_frozen_at"]:
        raise ValueError("Predictions must be frozen after pre-score enrollment")
    enrolled = {row["case_id"]: row for row in enrollment["cases"]}
    predicted = {row["case_id"]: row for row in predictions["cases"]}
    if set(enrolled) != set(predicted):
        raise ValueError("Predictions must contain every frozen enrollment case exactly once")
    for case_id, pre in enrolled.items():
        post = predicted[case_id]
        for field in (
            "cohort", "service", "source_provider", "source_record_ref", "source_release",
            "applicable_licenses", "attribution", "source_rights_confirmed",
            "rights_confirmation_ref", "study_authorized", "study_authorization_ref",
            "suppression_clear", "selection_plan_id", "selection_plan_created_at",
            "selected_at", "enrollment_frozen_at",
        ):
            if post[field] != pre[field]:
                raise ValueError(f"Prediction case {case_id} does not match pre-score enrollment")
        if _timestamp(post["prediction_frozen_at"], "prediction_frozen_at") <= _timestamp(
            enrollment["enrollment_frozen_at"], "enrollment_frozen_at",
        ):
            raise ValueError("A prediction predates the immutable enrollment")


def _private_root(destination: Path) -> tuple[Path, list[Path]]:
    destination = Path(destination).absolute()
    if "private_review" not in destination.parts:
        raise ValueError("Private study artifacts must be written beneath private_review/")
    index = destination.parts.index("private_review")
    root = Path(*destination.parts[:index + 1])
    directories = [root]
    current = root
    for component in destination.parts[index + 1:-1]:
        current = current / component
        directories.append(current)
    return root, directories


def write_private_json(document: Any, destination: Path) -> Path:
    destination = Path(destination).absolute()
    _, directories = _private_root(destination)
    if destination.is_symlink():
        raise ValueError("Private artifact cannot be a symlink")
    for directory in directories:
        if directory.is_symlink():
            raise ValueError("Private study directories cannot be symlinks")
        directory.mkdir(exist_ok=True, parents=True, mode=0o700)
        os.chmod(directory, 0o700)
    serialized = json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(serialized)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(destination, 0o400)
        directory_fd = os.open(destination.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except BaseException:
        try:
            destination.unlink()
        except OSError:
            pass
        raise
    return destination


def write_immutable_enrollment(document: dict[str, Any], destination: Path) -> dict[str, Any]:
    manifest = freeze_enrollment(document)
    write_private_json(manifest, destination)
    return manifest


def load_immutable_enrollment(path: Path) -> dict[str, Any]:
    path = Path(path)
    _, directories = _private_root(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Enrollment must be a regular, non-symlink file")
    for directory in directories:
        if directory.is_symlink() or not directory.is_dir() or stat.S_IMODE(directory.stat().st_mode) & 0o077:
            raise ValueError("Enrollment directories must be owner-only")
    if stat.S_IMODE(path.stat().st_mode) != 0o400:
        raise ValueError("Enrollment must be owner-readable only")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Enrollment cannot be read") from exc
    return validate_enrollment(value)


def random_seed_hex() -> str:
    return secrets.token_hex(32)
