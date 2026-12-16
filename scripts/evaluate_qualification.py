"""Developer evidence review and owner adjudication worksheet for the pinned live study."""
from __future__ import annotations
from collections import Counter
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]/"docs/engineering"
BASE = ROOT/"evidence/phase3"
SOURCE = BASE/"commercial_serial/result.json"

BASE_SERVICES = {"new_website_development", "website_redesign", "mobile_optimization",
                 "website_performance_optimization", "technical_seo", "contact_inquiry_improvements",
                 "website_maintenance"}


def relevant(niche):
    return BASE_SERVICES | ({"booking_system_integration"} if niche == "dentists" else
                            {"online_ordering"} if niche in {"restaurants","cafes"} else set())


def label(case, service):
    audit = case["audit"]
    if not audit or audit["status"] not in {"completed","partial"}:
        return "ambiguous", [], "An absent candidate or failed inspection leaves this service unverified."
    if audit["identity_status"] != "verified_official":
        return "ambiguous", [], "The candidate's affiliation requires corroboration."
    findings = audit["findings"]

    def matching(code, status="observed_present", page=None):
        return [f["id"] for f in findings if f["finding_code"] == code and f["observation_status"] == status
                and (page is None or f["source_url"] == page)]

    first = audit["pages"][0]
    home = first["final_url"]
    if service == "technical_seo" and first["outcome"] == "success":
        title = matching("seo.title.present", page=home)
        description = matching("seo.meta_description.present", page=home)
        missing = matching("seo.title.missing","observed_absent",page=home)
        if title and description:
            return "negative", title+description, "Presence of both metadata fields provides no scoped metadata repair case on the homepage."
        if missing and not title and any(f["id"] in missing and f["measurement_values"].get("head_present") is True for f in findings):
            return "positive", missing, "The corroborated homepage has a readable head and no document title. This supports a scoped correction to tab and bookmark labels."
        if title:
            return "negative", title, "The title exists; the remaining evidence at most supports a minor description improvement."
    if service == "website_maintenance" and first["outcome"] == "success" and home:
        landing = matching("availability.http_landing",page=home)
        if home.startswith("http://") and landing:
            return "positive", landing, "This published entry path served a corroborated homepage over HTTP. Reviewing the redirect is a specific maintenance opportunity."
        if home.startswith("https://") and first.get("tls_verified"):
            return "negative", matching("availability.http_response.success",page=home), "TLS was verified for the sampled homepage entry. There is no clear HTTP redirect repair in this sample."
    capability = {"booking_system_integration":"booking_link","online_ordering":"order_link",
                  "contact_inquiry_improvements":"direct_channel"}.get(service)
    if capability:
        existing = matching("capability."+capability+".detected")
        if existing:
            return "negative", existing, "The inspected scope contains the relevant published channel. A duplicate integration needs a separate rationale."
        return "ambiguous", [], "Limited static inspection cannot establish the business lacks the capability."
    return "ambiguous", [], "The retained observations do not establish a commercially material need for this service."


def confusion(rows, field):
    count = Counter(total=len(rows))
    for row in rows:
        if row["review"] == "ambiguous":
            count["ambiguous"] += 1
            continue
        predicted = row[field]
        actual = row["review"] == "positive"
        count["determinate"] += 1
        count[("true_" if predicted == actual else "false_") + ("positive" if predicted else "negative")] += 1
    for key in ("determinate","ambiguous","true_positive","true_negative","false_positive","false_negative"):
        count[key] += 0
    tp, fp, fn = count["true_positive"],count["false_positive"],count["false_negative"]
    return {**count,"precision":{"numerator":tp,"denominator":tp+fp,"value":tp/(tp+fp) if tp+fp else None},
            "recall":{"numerator":tp,"denominator":tp+fn,"value":tp/(tp+fn) if tp+fn else None}}


def main():
    study = json.loads(SOURCE.read_text())
    manifest = json.loads((ROOT/"cohorts/qualification-cohorts-v1.json").read_text())
    records = {p["lead_ref"]:p for key in ("representative","challenge") for p in manifest[key]}
    assert study["exit_code"] == 0 and study["cohort_sha256"] == manifest["records_sha256"]
    assert len(study["cases"]) == len(records)
    reviews = {}
    for case in study["cases"]:
        reviews[case["lead_ref"]] = {service:label(case,service) for service in sorted(relevant(case["niche"]))}
    decisions = []
    for case in study["cases"]:
        pin = records[case["lead_ref"]]
        audit = case["audit"]
        suggested = {row["service"]:row for row in audit["recommendations"]} if audit else {}
        services = {row["service"]:row for row in case["qualification"]["services"]}
        for service,(manual,refs,rationale) in reviews[case["lead_ref"]].items():
            suggestion, scored = suggested.get(service), services[service]
            decisions.append({"business":pin["name"],"group":case["group"],"lead_ref":case["lead_ref"],
                              "niche":pin["category"],"city":pin["city"],"candidate":pin["website"],
                              "service":service,"audit_ref":audit["audit_ref"] if audit else None,
                              "identity":audit["identity_status"] if audit else "unknown",
                              "recommendation":suggestion["classification"] if suggestion else "none",
                              "recommendation_positive":bool(suggestion and suggestion["classification"]=="evidence_supported"),
                              "qualification":scored["status"],"qualification_positive":scored["status"]=="qualified",
                              "review":manual,"reviewer_rationale":rationale,"review_evidence":refs,
                              "automated_evidence":scored["evidence"]})
    summary = {}
    for group in ("representative","challenge"):
        cases = [case for case in study["cases"] if case["group"]==group]
        rows = [row for row in decisions if row["group"]==group]
        classifications = Counter(case["qualification"]["status"] for case in cases)
        summary[group] = {"businesses":len(cases),"reports":dict(classifications),
                          "lead_qualified_yield":{"numerator":classifications["qualified"],"denominator":len(cases)},
                          "research_needed":{"numerator":classifications["research_needed"],"denominator":len(cases)},
                          "review_positive_services":sum(row["review"]=="positive" for row in rows),
                          "recommendations":confusion(rows,"recommendation_positive"),
                          "qualifications":confusion(rows,"qualification_positive"),
                          "services":{name:confusion([row for row in rows if row["service"]==name],"qualification_positive")
                                      for name in sorted({row["service"] for row in rows})}}
    result = {"reviewer":"Developer self-review","review_method":"Conservative scoped commercial label rubric applied to preserved audit facts before reading automated decisions within the evaluator. No independent reviewer or rendered measurements.",
              "scope":"Service decisions in separate fixed representative archive and challenge samples. Market prevalence is not inferred.",
              "summary":summary,"decisions":decisions}
    (BASE/"commercial-accuracy.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    with (BASE/"commercial-owner-review.csv").open("w",newline="") as file:
        fields = ["group","lead_ref","business","niche","city","service","audit_ref","identity",
                  "candidate","review_evidence","owner_label","owner_rationale"]
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        for row in decisions:
            projected = {**row,"review_evidence":" ".join(row["review_evidence"])}
            # Public names are untrusted spreadsheet input.
            for key in fields:
                value = projected.get(key)
                if isinstance(value,str) and value.lstrip().startswith(("=","+","-","@")):
                    projected[key] = "'"+value
            writer.writerow(projected)
    print(json.dumps({k:{kk:vv for kk,vv in v.items() if kk!="services"} for k,v in summary.items()},indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
