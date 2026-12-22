"""Conservative recommendation, proposal pricing, and template contracts."""
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

from pydantic import ValidationError

from app.api.v1.commercial_workspace import ProposalContent, ProjectPlanContent, ProposalPatch
from app.services.commercial_workspace import (
    ProposalPricing, SERVICE_CATALOG, SERVICE_LABELS, canonical_evidence_snapshot,
    calculate_pricing, evaluate_commercial_recommendations, project_plan_template,
)
from app.services.website_intelligence.recommendations import SERVICES


def _finding(code, state="observed_absent", url="https://example.test/", quality="high"):
    return SimpleNamespace(
        id=uuid4(), finding_code=code, observation_status=state, source_url=url,
        evidence_confidence=quality, measurement_values={"head_present": True},
        title=code, observation=f"Synthetic observation for {code}.",
        inspection_method="bounded_static_inspection", scope_limitations="Synthetic test only.",
        created_at=datetime.now(timezone.utc),
    )


def _place(*, category="restaurants", website="https://example.test/", association="verified_official"):
    return SimpleNamespace(
        id=uuid4(), primary_category=category, website=website,
        website_association_status=association, phone=None,
        website_status="present" if website else "unknown",
    )


def _audit(*, completed_at=None, status="completed"):
    return SimpleNamespace(
        id=uuid4(), status=status,
        completed_at=completed_at or datetime.now(timezone.utc),
        identity_status="verified_official", analyzer_versions={"website": "synthetic-test"},
    )


class CommercialWorkspaceContractTests(unittest.TestCase):
    def test_all_nine_existing_services_have_editable_templates(self):
        self.assertEqual(set(SERVICE_LABELS), set(SERVICES))
        self.assertEqual(set(SERVICE_CATALOG), set(SERVICES))
        for service in SERVICES:
            content = project_plan_template([service])
            validated = ProjectPlanContent.model_validate(content)
            self.assertEqual(validated.selected_services, [service])
            self.assertTrue(validated.objectives)
            self.assertTrue(validated.deliverables)
            self.assertTrue(validated.assumptions)

    def test_empty_or_unverified_evidence_never_turns_a_business_into_a_need(self):
        place = _place(category="restaurant", website=None, association="unavailable")
        result = evaluate_commercial_recommendations(
            place=place, audit=None, findings=[], identity_current=False,
        )
        self.assertEqual({row["service"] for row in result["services"]}, set(SERVICES))
        new_site = next(row for row in result["services"] if row["service"] == "new_website_development")
        redesign = next(row for row in result["services"] if row["service"] == "website_redesign")
        ordering = next(row for row in result["services"] if row["service"] == "online_ordering")
        self.assertEqual(new_site["state"], "insufficient_evidence")
        self.assertEqual(redesign["state"], "insufficient_evidence")
        self.assertEqual(ordering["state"], "insufficient_evidence")
        self.assertEqual(ordering["relevance"], "category_relevant")
        self.assertFalse(any(row["observations"] for row in result["services"]))

    def test_supported_recommendation_requires_fresh_identity_verified_source_evidence(self):
        place = _place(category="clinic")
        observation = _finding("seo.title.missing")
        complete_audit = _audit()
        result = evaluate_commercial_recommendations(
            place=place, audit=complete_audit, findings=[observation], identity_current=True,
            selected_services=["technical_seo"], now=datetime.now(timezone.utc),
        )
        seo = next(row for row in result["services"] if row["service"] == "technical_seo")
        self.assertEqual(seo["state"], "evidence_supported_recommendation")
        self.assertTrue(seo["user_selected"])
        self.assertEqual(seo["observations"][0]["source_url"], observation.source_url)
        self.assertEqual(seo["observations"][0]["evidence_quality"], "high")

        stale = evaluate_commercial_recommendations(
            place=place, audit=_audit(completed_at=datetime.now(timezone.utc) - timedelta(days=31)),
            findings=[observation], identity_current=True,
        )
        self.assertEqual(next(row for row in stale["services"] if row["service"] == "technical_seo")["state"],
                         "insufficient_evidence")

        uncertain = evaluate_commercial_recommendations(
            place=_place(association="candidate_uncertain"), audit=complete_audit,
            findings=[observation], identity_current=False,
        )
        self.assertEqual(next(row for row in uncertain["services"] if row["service"] == "technical_seo")["state"],
                         "insufficient_evidence")

    def test_opposing_same_page_observations_are_reported_as_conflict(self):
        findings = [
            _finding("seo.title.missing", state="observed_absent"),
            _finding("seo.title.present", state="observed_present"),
        ]
        result = evaluate_commercial_recommendations(
            place=_place(), audit=_audit(), findings=findings, identity_current=True,
        )
        seo = next(row for row in result["services"] if row["service"] == "technical_seo")
        self.assertEqual(seo["state"], "conflicting_evidence")
        self.assertEqual(len(seo["contradictory_evidence"]), 1)
        self.assertEqual(len(seo["observations"]), 2)

    def test_coffee_shop_is_relevant_to_investigate_without_implying_need(self):
        result = evaluate_commercial_recommendations(
            place=_place(category="coffee_shop"), audit=None, findings=[], identity_current=False,
        )
        ordering = next(row for row in result["services"] if row["service"] == "online_ordering")
        self.assertEqual(ordering["relevance"], "category_relevant")
        self.assertEqual(ordering["state"], "insufficient_evidence")

    def test_snapshot_persists_only_evidence_references_not_business_record_copy(self):
        place = _place()
        finding = _finding("seo.title.missing")
        snapshot = canonical_evidence_snapshot(
            place=place, audit=_audit(), findings=[finding], qualification_digest=None,
            identity_current=True,
        )
        self.assertEqual(snapshot["state"], "current")
        self.assertEqual(snapshot["finding_refs"], [str(finding.id)])
        self.assertNotIn("name", snapshot)
        self.assertNotIn("address", snapshot)
        self.assertNotIn("observation", snapshot)

    def test_pricing_uses_decimal_minor_units_and_separates_recurring_fees(self):
        pricing = ProposalPricing.model_validate({
            "currency": "PKR",
            "items": [
                {"label": "Build estimate", "billing_type": "hourly", "amount": "1000.25", "quantity": "1.5"},
                {"label": "Monthly upkeep", "billing_type": "recurring", "amount": "2500", "quantity": "1", "recurrence": "monthly"},
            ],
            "discount": {"mode": "percent", "value": "10"},
            "tax": {"mode": "amount", "value": "100.01"},
            "payment_milestones": [{"label": "Start", "percent": "50"}],
        })
        totals = calculate_pricing(pricing)
        self.assertEqual(totals["subtotal_minor"], 150038)
        self.assertEqual(totals["discount_minor"], 15004)
        self.assertEqual(totals["tax_minor"], 10001)
        self.assertEqual(totals["total_minor"], 145035)
        self.assertEqual(totals["recurring_minor_by_period"], {"monthly": 250000})
        self.assertTrue(totals["has_pricing"])
        self.assertEqual(calculate_pricing(ProposalPricing(currency="USD"))["has_pricing"], False)

    def test_invalid_amounts_recurrence_and_overdiscount_are_rejected(self):
        with self.assertRaises(ValidationError):
            ProposalPricing.model_validate({"items": [{"label": "bad", "amount": "-1"}]})
        with self.assertRaises(ValidationError):
            ProposalPricing.model_validate({"items": [{"label": "bad", "billing_type": "recurring", "amount": "1"}]})
        pricing = ProposalPricing.model_validate({
            "items": [{"label": "small", "amount": "10"}],
            "discount": {"mode": "amount", "value": "11"},
        })
        with self.assertRaisesRegex(ValueError, "Discount cannot exceed"):
            calculate_pricing(pricing)
        with self.assertRaises(ValidationError):
            ProposalContent.model_validate({"verified_observations": ["editable fake fact"]})
        with self.assertRaises(ValidationError):
            ProposalPatch.model_validate({"version": 1, "status": "sent"})


if __name__ == "__main__":
    unittest.main()
