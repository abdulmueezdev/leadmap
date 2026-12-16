"""Compare pre-enrolled service decisions with persisted output and edge fixtures."""
import json
from collections import Counter
from pathlib import Path

from app.services.website_intelligence.recommendations import EMITTED, evaluate_services
from app.services.website_intelligence.analyzers import analyze_capabilities, analyze_mobile, analyze_technical_seo
from app.services.website_intelligence.parsing import parse_html

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs/engineering"
HOME = "https://commercial.fixture.example.test/"
HEALTHY = '<title>Fixture business</title><meta name="description" content="Practice"><meta name="viewport" content="width=device-width">'

# Developer labels based on the literal fixtures, defined independently of evaluation.
FIXTURES = [
    ("healthy", "dentist", HEALTHY, '<a href="/booking">Book online</a><a href="/contact">Contact</a>',
     True, True, "III IINNNI", "Existing booking and contact routes. Title, description and viewport are present."),
    ("missing website", "dentist", None, "", False, False, "IIIIIIINI",
     "A blank provider field leaves the existence of a website unknown."),
    ("incomplete", "plumbing", "", "", True, False, "IIIIININI",
     "An incomplete inspection cannot support new work."),
    ("unknown identity", "plumbing", "", "", False, True, "IIIIININI",
     "The fixture candidate cannot be associated with this business."),
    ("missing homepage title", "dentist", HEALTHY.replace("<title>Fixture business</title>", ""),
     '<a href="/contact">Contact</a>', True, True, "IIIISI NNI", "The homepage head needs a descriptive title."),
    ("phone appointments", "dentist", HEALTHY, '<p>Call us to book.</p><a href="tel:+15125550100">Call</a>',
     True, True, "IIIIIPNNI", "A phone booking path exists. Explore digital scheduling only after review."),
    ("third-party ordering", "restaurant", HEALTHY,
     '<p>Call us to order.</p><a href="https://deliveroo.example.test/order">Order online</a><a href="/contact">Contact</a>',
     True, True, "IIIIINNNI", "The external link is an observed ordering path."),
    ("mobile markup", "plumbing", HEALTHY.split('<meta name="viewport"')[0], '<a href="/contact">Contact</a>',
     True, True, "IIPIINNNI", "Missing viewport supports a rendered check and the contact link is present."),
]


def metrics(rows):
    scores = Counter()
    for row in rows:
        manual, automated = row["manual"], row["automated"]
        if manual == "ambiguous":
            scores["ambiguous"] += 1
            continue
        scores["determinate"] += 1
        scores["exact"] += int(manual == automated)
        expected, observed = manual == "evidence_supported", automated == "evidence_supported"
        scores[("true_" if expected == observed else "false_") + ("positive" if observed else "negative")] += 1
    for key in ("ambiguous","determinate","exact","true_positive","true_negative","false_positive","false_negative"):
        scores[key] += 0
    tp, fp, fn = (scores[x] for x in ("true_positive","false_positive","false_negative"))
    return dict(scores, total=len(rows), coverage=scores["determinate"]/len(rows) if rows else None,
                precision=tp/(tp+fp) if tp+fp else None, recall=tp/(tp+fn) if tp+fn else None)


def main():
    declared = json.loads((DOCS/"cohorts/commercial-review-v1.json").read_text())
    pinned = json.loads((DOCS/"evidence/phase2c/pinned/result.json").read_text())
    pins = json.loads((DOCS/"cohorts/manchester-static-v1.json").read_text())["records"]
    services, labels = declared["services"], declared["labels"]
    rows, identity = [], []

    def compare(subject, case, grades, findings, emitted, identity_verified, complete, category, homepage, note):
        by_service = {r["service"]:r for r in emitted}
        model = {v["service_category"]:v for v in evaluate_services(findings, identity_verified=identity_verified,
                 category=category, complete=complete, homepage=homepage)}
        for service, grade in zip(services, grades):
            decision = model[service]
            recommendation = by_service.get(service)
            computed = decision["classification"]
            actual = recommendation["classification"] if recommendation else computed if computed not in EMITTED else "suppressed"
            manual = labels[grade]
            refs = recommendation["evidence"] if recommendation else []
            rows.append({
                "business":subject, "case":case, "niche":category, "service":service, "automated":actual,
                "manual":manual, "reason":note(service), "evidence_refs":refs,
                "relevant_findings":[f["finding_code"] for f in findings if f.get("id") in refs],
                "commercially_reasonable":None if manual == "ambiguous" else
                    (manual == actual or manual in EMITTED and actual in {"minor_improvement","requires_verification"}),
                "requires_stronger_evidence":manual in {"ambiguous","requires_verification","insufficient_evidence"},
            })

    for label, audit, pin in zip(declared["rows"], pinned["audits"], pins, strict=True):
        assert label["lead_ref"] == audit["lead_ref"] == pin["lead_ref"]
        identity.append({"business":pin["name"],"lead_ref":pin["lead_ref"],"audit_ref":audit["audit_ref"],
                         "expected":label["identity"],"actual":audit["identity_status"],
                         "review_reason":label["identity_reason"],"support":audit["identity_support"]})
        def note(service):
            if service == "technical_seo":
                return label["seo_reason"]
            if service in {"booking_system_integration","online_ordering"}:
                return "The retained trade niche lacks an observed customer journey for this service."
            if service == "website_performance_optimization":
                return "One local response sample leaves commercial materiality ambiguous."
            if service == "contact_inquiry_improvements" and label["identity"] == "verified_official":
                return "The diagnostic had a contact path or corroborated public phone."
            return "The reviewed public pages provide insufficient business-specific support for this service."
        findings = [{**f,"evidence_confidence":f["confidence"]} for f in audit["findings"]]
        compare(pin["name"], "live", label["labels"], findings, audit["recommendations"],
                audit["identity_status"]=="verified_official", audit["status"]=="completed",
                pin["category"], audit["pages"][0]["final_url"], note)

    for name, category, head, body, verified, complete, grades, reason in FIXTURES:
        findings = []
        if head is not None:
            page = parse_html(HOME, f"<html><head>{head}</head><body>{body}</body></html>".encode())
            findings = analyze_mobile([page]) + analyze_technical_seo([page]) + analyze_capabilities([page], HOME, category)[0]
        for index, finding in enumerate(findings):
            finding["id"] = f"fixture:{name}:{index}"
        model = evaluate_services(findings, identity_verified=verified, category=category, complete=complete, homepage=HOME)
        emitted = [{"service":r["service_category"],"classification":r["classification"],
                    "evidence":[findings[i]["id"] for i in r["evidence_indices"]]} for r in model if r["classification"] in EMITTED]
        grade_codes = grades.replace(" ","")
        assert len(grade_codes) == len(services)
        compare(name, "fixture", grade_codes, findings, emitted, verified, complete, category, HOME, lambda _:reason)
    result = {"reviewer":declared["reviewer"],"metrics":metrics(rows),"identity":identity,
              "live":metrics([r for r in rows if r["case"] == "live"]),
              "fixtures":metrics([r for r in rows if r["case"] == "fixture"]),
              "service_metrics":{s:metrics([r for r in rows if r["service"]==s]) for s in services},
              "linked_emissions":sum(bool(r["evidence_refs"]) for r in rows),
              "emissions":sum(r["automated"] in EMITTED for r in rows),"decisions":rows}
    (DOCS/"evidence/phase2c/commercial-accuracy.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({k:result[k] for k in ("metrics","live","fixtures","emissions","linked_emissions")}, indent=2))
    return 0 if len(rows) >= 60 and result["emissions"] == result["linked_emissions"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
