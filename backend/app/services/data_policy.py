"""Fail-closed provider rights and attribution decisions used by every path."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class LicenseRule:
    license_id: str
    attribution: str
    retention_allowed: bool
    analysis_allowed: bool
    export_allowed: bool


OVERTURE_SOURCE_LICENSES: dict[str, LicenseRule] = {
    # v2 source lists also include Overture's own confidence/provenance records.
    "overture": LicenseRule("CDLA-Permissive-2.0", "Overture Maps Foundation", True, True, True),
    "meta": LicenseRule("CDLA-Permissive-2.0", "Meta", True, True, True),
    "microsoft": LicenseRule("CDLA-Permissive-2.0", "Microsoft", True, True, True),
    "pinmeto": LicenseRule("CDLA-Permissive-2.0", "PinMeTo", True, True, True),
    "krick": LicenseRule("CDLA-Permissive-2.0", "Krick", True, True, True),
    "renderseo": LicenseRule("CDLA-Permissive-2.0", "RenderSEO", True, True, True),
    "dac": LicenseRule("CDLA-Permissive-2.0", "DAC", True, True, True),
    "brightquery": LicenseRule("CDLA-Permissive-2.0", "BrightQuery", True, True, True),
    "birdeye": LicenseRule("CDLA-Permissive-2.0", "Birdeye", True, True, True),
    "uberall": LicenseRule("CDLA-Permissive-2.0", "Uberall", True, True, True),
    "opentravel": LicenseRule("CDLA-Permissive-2.0", "OpenTravel Alliance", True, True, True),
    "alltheplaces": LicenseRule("CC0-1.0", "AllThePlaces", True, True, True),
    # Foursquare is intentionally denied until its complete Apache NOTICE can
    # be surfaced in both the API documentation and every redistributed export.
    "foursquare": LicenseRule("Apache-2.0", "Foursquare", False, False, False),
}

GOOGLE_PROVIDER = "google_places"
OVERTURE_PROVIDER = "overture_places"
USER_IMPORT_PROVIDER = "user_import"
FIXTURE_PROVIDER = "fixture"

_PROHIBITED_USER_IMPORT_SOURCES = (
    "google", "gmb", "yelp", "here maps", "here platform",
)


class DataPolicyError(ValueError):
    def __init__(self, code: str = "data_policy_denied"):
        super().__init__(code)
        self.code = code


def evaluate_overture_sources(sources: Any) -> dict[str, Any]:
    if not isinstance(sources, list) or not sources:
        raise DataPolicyError("provider_provenance_missing")
    datasets: list[str] = []
    rules: list[LicenseRule] = []
    for source in sources:
        if not isinstance(source, dict):
            raise DataPolicyError("provider_provenance_invalid")
        dataset = source.get("dataset")
        if not isinstance(dataset, str) or not dataset:
            raise DataPolicyError("provider_source_unknown")
        dataset = dataset.casefold()
        rule = OVERTURE_SOURCE_LICENSES.get(dataset)
        if not rule or not (rule.retention_allowed and rule.analysis_allowed and rule.export_allowed):
            raise DataPolicyError("provider_source_not_approved")
        declared_license = source.get("license")
        if declared_license and declared_license != rule.license_id:
            raise DataPolicyError("provider_license_mismatch")
        datasets.append(dataset)
        rules.append(rule)
    names = ", ".join(sorted({rule.attribution for rule in rules}))
    licenses = sorted({rule.license_id for rule in rules})
    return {
        "source_datasets": sorted(set(datasets)),
        "applicable_licenses": licenses,
        "license_id": ";".join(licenses),
        "retention_allowed": True,
        "analysis_allowed": True,
        "export_allowed": True,
        "attribution": f"© Overture Maps Foundation; source data: {names}.",
    }


def _overture_policy_for_record(license_id: str | None, provenance: Any) -> dict[str, Any]:
    sources = provenance.get("sources") if isinstance(provenance, dict) else provenance
    policy = evaluate_overture_sources(sources)
    declared_licenses = set((license_id or "").split(";"))
    if declared_licenses != set(policy["applicable_licenses"]):
        raise DataPolicyError("provider_license_mismatch")
    return policy


def evaluate_user_import(source_information: str, permission_confirmed: bool) -> dict[str, Any]:
    if not permission_confirmed:
        raise DataPolicyError("user_permission_confirmation_required")
    normalized = " ".join(source_information.casefold().split())
    if not normalized:
        raise DataPolicyError("user_source_information_required")
    if any(source in normalized for source in _PROHIBITED_USER_IMPORT_SOURCES):
        raise DataPolicyError("restricted_provider_import_denied")
    return {
        "source_datasets": ["user_supplied"],
        "applicable_licenses": ["user_attested_permission"],
        "license_id": "user_attested_permission",
        "retention_allowed": True,
        "analysis_allowed": True,
        "export_allowed": True,
        "attribution": f"User-supplied data; declared source: {source_information.strip()}",
    }


def can_retain(provider: str, license_id: str | None, provenance: Any = None) -> bool:
    if provider == OVERTURE_PROVIDER:
        try:
            return bool(_overture_policy_for_record(license_id, provenance)["retention_allowed"])
        except DataPolicyError:
            return False
    if provider == USER_IMPORT_PROVIDER:
        return isinstance(provenance, dict) and provenance.get("user_attested_permission") is True and license_id == "user_attested_permission"
    if provider == FIXTURE_PROVIDER:
        return True
    # Google remains blocked regardless of a mutable environment flag.
    return False


def can_analyze(provider: str, license_id: str | None, provenance: Any = None) -> bool:
    if not can_retain(provider, license_id, provenance):
        return False
    if provider == OVERTURE_PROVIDER:
        try:
            return bool(_overture_policy_for_record(license_id, provenance)["analysis_allowed"])
        except DataPolicyError:
            return False
    return provider in {USER_IMPORT_PROVIDER, FIXTURE_PROVIDER}


def can_export(provider: str, license_id: str | None, provenance: Any = None) -> bool:
    if not can_retain(provider, license_id, provenance):
        return False
    if provider == OVERTURE_PROVIDER:
        try:
            return bool(_overture_policy_for_record(license_id, provenance)["export_allowed"])
        except DataPolicyError:
            return False
    return provider in {USER_IMPORT_PROVIDER, FIXTURE_PROVIDER}
