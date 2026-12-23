"""Independent deterministic cases for the versioned qualification formula."""
from copy import deepcopy
from datetime import datetime, timedelta
import unittest
from uuid import uuid4

from pydantic import ValidationError

from app.services.qualification import ProfileInput, Weights, evaluate


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 16, 12)
        self.home = "https://business.example.test/"
        self.lead = {"id":str(uuid4()), "allowed":True,"suppressed":False,"identity_current":True,
                     "city":"Manchester", "country":"United Kingdom", "category":"dentist"}
        self.audit = {"status":"completed","identity_status":"verified_official","completed_at":self.now,
                      "homepage":self.home}
        self.findings = [self.finding("title", "seo.title.missing", "observed_absent", {"head_present":True})]
        self.contact = [{"channel":"business_phone","source":"provider_record","verified":False}]

    def finding(self, key, code, state="observed_present", values=None):
        return {"id":key,"code":code,"state":state,"confidence":"high","source_url":self.home,"values":values or {}}

    def evaluate(self, *, profile=None, lead=None, audit=None, findings=None, recommendations=None, contact=None, reviews=None):
        return evaluate(profile or ProfileInput(name="SEO", services=["technical_seo"]),
                        self.lead if lead is None else lead, self.audit if audit is None else audit,
                        self.findings if findings is None else findings, recommendations or {},
                        self.contact if contact is None else contact, reviews or {}, self.now)

    def test_qualified_with_linked_title_and_bounds(self):
        result = self.evaluate()
        self.assertEqual(result["status"], "qualified")
        self.assertEqual(result["services"][0]["evidence_ids"], ["title"])
        self.assertEqual(result["priority"]["value"], 69)
        self.assertLessEqual(result["confidence"]["value"], 100)

    def test_healthy_scoped_inspection(self):
        findings = [self.finding("title", "seo.title.present"), self.finding("desc", "seo.meta_description.present")]
        self.assertEqual(self.evaluate(findings=findings)["status"], "low_opportunity")
        self.assertEqual(self.evaluate(findings=[])["status"], "research_needed")

    def test_unknown_website_identity_failed_and_expired(self):
        cases = (
            self.evaluate(lead={**self.lead,"identity_current":False},audit={}),
            self.evaluate(audit={**self.audit,"identity_status":"candidate_uncertain"}),
            self.evaluate(audit={**self.audit,"status":"failed"}),
            self.evaluate(audit={**self.audit,"completed_at":self.now-timedelta(days=31)}),
        )
        for result in cases:
            self.assertEqual(result["status"], "research_needed")
            self.assertIsNone(result["priority"]["value"])
            self.assertIsNone(result["opportunity"]["value"])

    def test_attested_absence_is_a_research_candidate_not_a_confirmed_opportunity(self):
        lead = {**self.lead, "identity_current": False,
                "website_investigation": {"status": "user_attested_absence", "authority": "user_attested"}}
        result = self.evaluate(lead=lead, audit={})
        self.assertEqual(result["status"], "research_needed")
        self.assertEqual(result["services"][0]["status"], "research_needed")
        self.assertEqual(result["services"][0]["evidence_class"], "insufficient_evidence")
        self.assertEqual(result["services"][0]["buying_interest"], "not_assessed")
        self.assertEqual(result["services"][0]["human_assessment_authority"], "none_recorded")
        self.assertEqual(result["services"][0]["evidence_ids"], [])

    def test_new_website_and_redesign_remain_unqualified_without_identity_evidence(self):
        profile = ProfileInput(name="Website research", services=["new_website_development", "website_redesign"])
        result = self.evaluate(profile=profile, audit={}, findings=[])

        self.assertEqual(result["status"], "research_needed")
        self.assertEqual([item["status"] for item in result["services"]], ["research_needed", "research_needed"])
        self.assertTrue(all(item["evidence_ids"] == [] for item in result["services"]))
        self.assertIn("missing provider URL does not establish website absence", result["services"][0]["next_investigation"])
        self.assertIn("missing URL does not establish redesign need", result["services"][1]["next_investigation"])

    def test_detected_issue_is_not_buying_interest_or_independent_review(self):
        service = self.evaluate()["services"][0]
        self.assertEqual(service["evidence_class"], "automated_service_relevant_observation")
        self.assertEqual(service["buying_interest"], "not_assessed")
        self.assertEqual(service["human_assessment_authority"], "none_recorded")

    def test_partial_service_specific_evidence(self):
        partial = {**self.audit,"status":"partial"}
        self.assertEqual(self.evaluate(audit=partial)["status"], "qualified")
        self.assertEqual(self.evaluate(audit=partial,findings=[])["status"], "research_needed")
        high_minimum = ProfileInput(name="SEO",services=["technical_seo"],min_evidence=90)
        self.assertEqual(self.evaluate(audit=partial,profile=high_minimum)["status"], "promising")

    def test_policy_suppression_and_profile_target(self):
        for updates in ({"allowed":False},{"suppressed":True}):
            result = self.evaluate(lead={**self.lead,**updates})
            self.assertEqual(result["status"], "excluded")
            self.assertIsNone(result["priority"]["value"])
        outsiders = ProfileInput(name="SEO",services=["technical_seo"],countries=["Canada"])
        outside = self.evaluate(profile=outsiders)
        self.assertEqual(outside["status"], "outside_target")
        self.assertEqual(outside["fit"]["evidence"][0]["observed"], "United Kingdom")
        self.assertEqual(outside["fit"]["evidence"][0]["targets"], ["canada"])
        self.assertEqual(self.evaluate(profile=outsiders,lead={**self.lead,"country":None})["status"], "promising")

    def test_contact_unknown_keeps_priority_unavailable(self):
        result = self.evaluate(contact=[])
        self.assertEqual(result["status"], "qualified")
        self.assertIsNone(result["priority"]["value"])
        self.assertIsNone(result["contactability"]["value"])

    def test_existing_booking_defeats_suggestion(self):
        profile = ProfileInput(name="Booking",services=["booking_system_integration","technical_seo"])
        findings = [*self.findings,self.finding("booking", "capability.booking_link.detected")]
        result = self.evaluate(profile=profile,findings=findings)
        self.assertEqual(result["services"][0]["status"], "low_opportunity")
        self.assertEqual(result["services"][1]["status"], "qualified")

    def test_duplicate_findings_do_not_amplify_priority(self):
        clone = {**self.findings[0],"id":"other"}
        self.assertEqual(self.evaluate(findings=[*self.findings,clone])["priority"]["value"],
                         self.evaluate()["priority"]["value"])

    def test_invalid_weights_and_sensitivity(self):
        for weights in ({"opportunity":39,"contactability":25,"fit":36},
                        {"opportunity":65,"fit":25,"contactability":15}):
            with self.assertRaises(ValidationError):
                Weights.model_validate(weights)
        custom = ProfileInput(name="SEO",services=["technical_seo"],
                              weights=Weights(opportunity=50,contactability=10,fit=40))
        self.assertEqual(self.evaluate(profile=custom)["priority"]["value"], 75)

    def test_confirmation_and_dismissal_preserve_observations(self):
        service = "booking_system_integration"
        profile = ProfileInput(name="Booking",services=[service])
        evidence = [self.finding("phone-booking", "capability.phone_booking.detected"),
                    self.finding("booking-absence", "capability.booking_link.not_detected", "observed_absent")]
        advice = {service:{"classification":"requires_verification","refs":["phone-booking","booking-absence"],
                           "rationale":"Check scheduling needs."}}
        original = deepcopy(evidence)
        reviewed = self.evaluate(profile=profile,findings=evidence,recommendations=advice,reviews={
            service:{"state":"confirmed","observation":"Reviewed the published telephone scheduling instructions."}})
        self.assertEqual(reviewed["status"], "qualified")
        self.assertEqual(self.evaluate(reviews={"technical_seo":{"state":"dismissed"}})["status"], "excluded")
        self.assertEqual(evidence, original)
