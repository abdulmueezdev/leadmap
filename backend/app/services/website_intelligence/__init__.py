"""Traceable, deterministic website intelligence analyzers."""

ANALYZER_VERSION = "1.1.0"
STATIC_PROFILE = "static-html-v1"
POLICY_VERSION = "commercial-v1"
REQUIRED_STATIC = (
    "website_resolution", "availability", "page_discovery", "html_parsing", "static_scope_assessment",
    "identity_analysis", "mobile_static", "performance_static", "technical_seo", "conversion_capabilities",
    "technology_detection", "public_contacts", "recommendations",
)
BROWSER_ANALYSIS_STATUS = "disabled_unisolated"


def audit_versions():
    return {"website_intelligence": ANALYZER_VERSION, "profile": STATIC_PROFILE,
            "recommendations": POLICY_VERSION, "browser": BROWSER_ANALYSIS_STATUS}


def static_complete(stages, *, identity_verified):
    """A missing required result cannot silently turn into a successful audit."""
    for stage in REQUIRED_STATIC:
        value = stages.get(stage)
        if stage == "website_resolution":
            if value != ("verified_official" if identity_verified else "candidate_uncertain"):
                return False
        elif stage == "recommendations" and not identity_verified:
            if value != "withheld_identity_unverified":
                return False
        elif value not in {"completed", "completed_static_only"}:
            return False
    return True
