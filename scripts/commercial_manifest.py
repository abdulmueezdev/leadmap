"""Freeze and validate private enrollment-plus-prediction manifests for review."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from datetime import datetime
from pathlib import Path
from typing import Any


PREDICTIONS = {
    "qualified": "positive",
    "low_opportunity": "negative",
    "outside_target": "negative",
    "excluded": "negative",
}
ALLOWED_CLASSIFICATIONS = {*PREDICTIONS, "promising", "research_needed", "unlabeled"}
ALLOWED_LICENSES = {"CDLA-Permissive-2.0", "CC0-1.0"}
CASE_FIELDS = {
    "case_id", "cohort", "service", "source_provider", "source_record_ref", "source_release",
    "applicable_licenses", "attribution", "source_rights_confirmed", "rights_confirmation_ref",
    "study_authorized", "study_authorization_ref", "suppression_clear", "selection_plan_id",
    "selection_plan_created_at", "selected_at", "enrollment_frozen_at", "prediction_frozen_at",
    "automated_classification", "model_version", "input_sha256", "evidence_sha256",
}
FROZEN_CASE_FIELDS = CASE_FIELDS | {"prediction_digest", "metrics_eligible"}
HEX_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
MANIFEST_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _sha256(value: Any) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def _timestamp(value: Any, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} is required")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be an ISO timestamp") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{field} must include a timezone")
    return parsed


def prediction_digest(case: dict[str, Any]) -> str:
    frozen = {
        "case_id": case["case_id"],
        "cohort": case["cohort"],
        "service": case["service"],
        "source_release": case["source_release"],
        "automated_classification": case["automated_classification"],
        "prediction_frozen_at": case["prediction_frozen_at"],
        "model_version": case["model_version"],
        "input_sha256": case["input_sha256"],
        "evidence_sha256": case["evidence_sha256"],
    }
    return _sha256(frozen)


def _validate_case(raw: dict[str, Any], manifest_frozen_at: datetime) -> dict[str, Any]:
    if not isinstance(raw, dict) or set(raw) != CASE_FIELDS:
        raise ValueError("A case must use the fixed private manifest schema")
    for field in ("case_id", "cohort", "service", "source_record_ref", "source_release",
                  "attribution", "rights_confirmation_ref", "study_authorization_ref",
                  "selection_plan_id", "model_version"):
        if not isinstance(raw[field], str) or not raw[field].strip():
            raise ValueError(f"{field} is required")
    if raw["source_provider"] != "overture_places":
        raise ValueError("Only the approved Overture provider may enter this evaluation manifest")
    if raw["source_rights_confirmed"] is not True or raw["study_authorized"] is not True:
        raise ValueError("Source rights and study authorization must be confirmed before freezing")
    if raw["suppression_clear"] is not True:
        raise ValueError("A suppressed or unverified case cannot enter an eligible manifest")
    licenses = raw["applicable_licenses"]
    if not isinstance(licenses, list) or not licenses or any(value not in ALLOWED_LICENSES for value in licenses):
        raise ValueError("Applicable source licenses must be explicitly approved")
    for field in ("input_sha256", "evidence_sha256"):
        if not isinstance(raw[field], str) or not HEX_SHA256_RE.fullmatch(raw[field]):
            raise ValueError(f"{field} must be a lowercase SHA-256 digest")
    if raw["automated_classification"] not in ALLOWED_CLASSIFICATIONS:
        raise ValueError("Unsupported frozen automated classification")

    plan_at = _timestamp(raw["selection_plan_created_at"], "selection_plan_created_at")
    selected_at = _timestamp(raw["selected_at"], "selected_at")
    enrolled_at = _timestamp(raw["enrollment_frozen_at"], "enrollment_frozen_at")
    predicted_at = _timestamp(raw["prediction_frozen_at"], "prediction_frozen_at")
    if not plan_at <= selected_at < enrolled_at < predicted_at <= manifest_frozen_at:
        raise ValueError("Selection plan, enrollment, prediction and manifest must be frozen in order")

    case = dict(raw)
    case["applicable_licenses"] = sorted(set(licenses))
    case["metrics_eligible"] = True
    case["prediction_digest"] = prediction_digest(case)
    return case


def freeze_manifest(document: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(document, dict) or set(document) != {"manifest_id", "manifest_frozen_at", "cases"}:
        raise ValueError("Manifest input must use the fixed top-level schema")
    manifest_id = document["manifest_id"]
    if not isinstance(manifest_id, str) or not MANIFEST_ID_RE.fullmatch(manifest_id) or ".." in manifest_id:
        raise ValueError("manifest_id is invalid")
    frozen_at = _timestamp(document["manifest_frozen_at"], "manifest_frozen_at")
    raw_cases = document["cases"]
    if not isinstance(raw_cases, list) or not raw_cases:
        raise ValueError("At least one fully authorized case is required")
    cases = [_validate_case(case, frozen_at) for case in raw_cases]
    case_ids = [case["case_id"] for case in cases]
    if len(set(case_ids)) != len(case_ids):
        raise ValueError("Case IDs must be unique in the frozen manifest")
    cases.sort(key=lambda case: case["case_id"])
    manifest = {
        "schema_version": 1,
        "manifest_id": manifest_id,
        "manifest_frozen_at": document["manifest_frozen_at"],
        "case_count": len(cases),
        "cases": cases,
    }
    manifest["manifest_sha256"] = _sha256(manifest)
    return manifest


def validate_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(manifest, dict):
        raise ValueError("Manifest must be a JSON object")
    expected_keys = {"schema_version", "manifest_id", "manifest_frozen_at", "case_count", "cases", "manifest_sha256"}
    if (set(manifest) != expected_keys or type(manifest.get("schema_version")) is not int
            or manifest.get("schema_version") != 1):
        raise ValueError("Unsupported frozen manifest schema")
    supplied_sha = manifest.get("manifest_sha256")
    payload = {key: value for key, value in manifest.items() if key != "manifest_sha256"}
    if not isinstance(supplied_sha, str) or not HEX_SHA256_RE.fullmatch(supplied_sha) or _sha256(payload) != supplied_sha:
        raise ValueError("Manifest checksum does not match the frozen content")
    if (not isinstance(manifest.get("manifest_id"), str)
            or not MANIFEST_ID_RE.fullmatch(manifest["manifest_id"])
            or ".." in manifest["manifest_id"]):
        raise ValueError("manifest_id is invalid")
    frozen_at = _timestamp(manifest.get("manifest_frozen_at"), "manifest_frozen_at")
    cases = manifest.get("cases")
    if (not isinstance(cases, list) or not cases or type(manifest.get("case_count")) is not int
            or manifest.get("case_count") != len(cases)):
        raise ValueError("Frozen manifest case count is invalid")
    seen = set()
    for case in cases:
        if not isinstance(case, dict) or set(case) != FROZEN_CASE_FIELDS or case.get("metrics_eligible") is not True:
            raise ValueError("Manifest contains an ineligible or malformed case")
        expected = _validate_case({key: value for key, value in case.items() if key in CASE_FIELDS}, frozen_at)
        if expected != case:
            raise ValueError("Frozen case or prediction digest is not canonical")
        if case["case_id"] in seen:
            raise ValueError("Case IDs must be unique in the frozen manifest")
        seen.add(case["case_id"])
    if cases != sorted(cases, key=lambda case: case["case_id"]):
        raise ValueError("Manifest cases are not in canonical order")
    return manifest


def write_immutable_manifest(document: dict[str, Any], destination: Path) -> dict[str, Any]:
    destination = Path(destination)
    if "private_review" not in destination.parts:
        raise ValueError("Frozen manifests must be written under private_review/")
    private_index = destination.parts.index("private_review")
    private_root = Path(*destination.parts[:private_index + 1])
    if private_root.is_symlink():
        raise ValueError("private_review/ cannot be a symlink")
    private_root.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(private_root, 0o700)
    current = private_root
    for component in destination.parts[private_index + 1:-1]:
        current = current / component
        if current.is_symlink():
            raise ValueError("Frozen manifest directories cannot be symlinks")
        current.mkdir(exist_ok=True, mode=0o700)
        os.chmod(current, 0o700)
    manifest = freeze_manifest(document)
    serialized = json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(serialized)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(destination, 0o400)
    except BaseException:
        try:
            os.unlink(destination)
        except OSError:
            pass
        raise
    return manifest


def load_immutable_manifest(path: Path) -> dict[str, Any]:
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Manifest must be a regular, non-symlink file")
    if "private_review" not in path.parts:
        raise ValueError("Frozen manifest must be read from private_review/")
    private_index = path.parts.index("private_review")
    private_root = Path(*path.parts[:private_index + 1])
    current = private_root
    private_directories = [private_root]
    for component in path.parts[private_index + 1:-1]:
        current = current / component
        private_directories.append(current)
    for directory in private_directories:
        if directory.is_symlink():
            raise ValueError("Frozen manifest directories cannot be symlinks")
        if not directory.is_dir() or stat.S_IMODE(directory.stat().st_mode) & 0o077:
            raise ValueError("Frozen manifest directories must be owner-only")
    mode = stat.S_IMODE(path.stat().st_mode)
    if mode & 0o277 or mode != 0o400:
        raise ValueError("Frozen manifest must be owner-readable only before review")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Frozen manifest cannot be read") from exc
    return validate_manifest(manifest)
