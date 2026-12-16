"""Enroll Phase 3 review cohorts from retained licensed local Overture records."""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from app.services.data_policy import can_analyze, evaluate_overture_sources
from pilot_evidence import ROOT, RELEASE, digest, lead_ref, load_cohort, page_url, ref
from reconcile_historical_pilots import copied_cluster

REPRESENTATIVE_COUNT = 30
CHALLENGE_SLOTS = (4, 11, 2, 12, 1, 6)
TARGETS = {"dentists","restaurants","plumbers","roofers","cafes"}


def project(row):
    policy = evaluate_overture_sources(row["source_provenance"]["sources"])
    if (row["source_data_version"] != RELEASE or not row["retention_allowed"] or not row["analysis_allowed"]
            or not can_analyze("overture_places", row["license_id"], row["source_provenance"])):
        return None
    sources = []
    for source in row["source_provenance"]["sources"]:
        projected = {key:source[key] for key in ("dataset","license","version","property","update_time") if key in source}
        if source.get("record_id"):
            projected["source_ref"] = ref("source",source["record_id"])
        sources.append(projected)
    try:
        website = page_url(row["website"])
    except Exception:
        website = None
    return {"lead_ref":lead_ref(row),"name":row["name"],"city":row["city"],"country":row["country"],
            "category":row["category"],"primary_category":row["primary_category"],
            "source_provider":"overture_places","source_data_version":RELEASE,"collected_at":row["collected_at"],
            "website":website,"license_id":policy["license_id"],"attribution":policy["attribution"],
            "applicable_licenses":policy["applicable_licenses"],
            "source_provenance":{"provider":"overture_places","release":RELEASE,"sources":sources,
                                 "source_datasets":policy["source_datasets"],
                                 "collection_method":"Retained Phase 2 Overture discovery snapshot"},
            "discovery_ref":ref("scan",row["scan_id"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshots",nargs="+",type=Path)
    args = parser.parse_args()
    groups, seen = defaultdict(list),set()
    for source in args.snapshots:
        with copied_cluster(source) as (_, read):
            records = read("""
                SELECT DISTINCT ON (p.external_provider_id) p.external_provider_id, p.name, p.city,p.country,
                p.website,p.primary_category,p.source_data_version,p.source_provenance,p.collected_at,
                p.license_id,p.analysis_allowed,p.retention_allowed,s.id AS scan_id,s.category
                FROM places p JOIN search_session_places m ON p.id=m.place_id
                JOIN search_sessions s ON s.id=m.session_id AND s.user_id=p.user_id
                WHERE p.source_provider='overture_places' AND s.provider='overture_places'
                  AND s.status='completed' AND p.external_provider_id IS NOT NULL
                ORDER BY p.external_provider_id, s.created_at
            """)
        for row in records:
            if row["category"] not in TARGETS:
                continue
            index = lead_ref(row)
            if index in seen:
                continue
            record = project(row)
            if record:
                groups[(record["city"].casefold(),record["category"])].append(record)
                seen.add(index)
    for rows in groups.values():
        rows.sort(key=lambda row:digest(["qualification-representative-v1",row["lead_ref"]]))
    representative = []
    while len(representative)<REPRESENTATIVE_COUNT and any(groups.values()):
        for group in sorted(groups):
            if groups[group] and len(representative)<REPRESENTATIVE_COUNT:
                representative.append(groups[group].pop(0))
    enrolled = {row["lead_ref"] for row in representative}
    prior = {row["slot"]:row for row in load_cohort()["records"]}
    challenge = []
    for slot in CHALLENGE_SLOTS:
        pin = prior[slot]
        if pin["lead_ref"] in enrolled:
            continue
        challenge.append({**pin,"country":"United Kingdom","challenge_source_slot":slot})
        if len(challenge) == 4:
            break
    manifest = {"version":"qualification-cohorts-v1","release":RELEASE,
                "enrollment_rule":"Deterministic hash ordering within archived city/category strata, round-robin. No website quality or presence filter.",
                "selection_limits":"Archived query slices are a coverage sample of retained records, not a market prevalence sample.",
                "challenge_rule":"Preselected historical cases with ambiguous identity, sparse evidence, and possible improvements. Deduplicated from representative records.",
                "representative":representative,"challenge":challenge}
    manifest["records_sha256"] = digest([representative,challenge])
    target = ROOT/"docs/engineering/cohorts/qualification-cohorts-v1.json"
    target.write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n")
    print("Enrolled",len(representative),len(challenge),"strata",sorted(groups),"sha256",manifest["records_sha256"])
    return 0 if len(representative) == REPRESENTATIVE_COUNT and len(challenge) > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
