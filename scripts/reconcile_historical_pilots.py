"""One-time readback of specified, stopped LeadMap integration snapshots. Never reads runtime secrets."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from pilot_evidence import (COHORT, PIN, PROVIDER, PUBLIC_EVIDENCE, READ_AUDITS, RELEASE, ROOT,
                            audit_snapshot, digest, lead_ref, load_cohort, page_url, ref, require)

PG = ROOT / ".toolchains/postgresql-16.16/bin"


@contextlib.contextmanager
def copied_cluster(original):
    original = original.resolve()
    source = original / "pgdata"
    require(original.parent == Path(tempfile.gettempdir()).resolve() and original.name.startswith("leadmap-verify.")
            and (source / "PG_VERSION").read_text().strip() == "16" and not (source / "postmaster.pid").exists()
            and not source.is_symlink() and not any(p.is_symlink() for p in source.rglob("*")), "not_stopped_test_data")
    with tempfile.TemporaryDirectory(dir="/private/tmp", prefix="leadmap-copy-") as tmp:
        dest = Path(tmp) / "data"
        shutil.copytree(source, dest)
        dest.chmod(0o700)
        cmd = [str(PG / "pg_ctl"), "-D", str(dest)]

        def read(sql):
            value = subprocess.check_output([
                str(PG / "psql"), "-X", "-w", "-h", tmp, "-p", "57547", "-U", "postgres", "-d",
                "leadmap_e2e", "-At", "-v", "ON_ERROR_STOP=1", "-c",
                "SELECT coalesce(json_agg(q),'[]'::json) FROM (" + sql + ") q",
            ], text=True)
            return json.loads(value)

        try:
            subprocess.run(cmd + ["-l", tmp + "/log", "-o",
                           f"-c listen_addresses='' -c default_transaction_read_only=on -p 57547 -k {tmp}",
                           "start", "-w"], check=True, stdout=subprocess.DEVNULL)
            yield original / "evidence", read
        finally:
            if (dest / "postmaster.pid").exists():
                subprocess.run(cmd + ["stop", "-m", "fast", "-w"], check=True, stdout=subprocess.DEVNULL)


def pinned_record(n, row, receipt):
    sources = []
    for source in row["source_provenance"]["sources"]:
        projected = {k: source.get(k) for k in ("dataset", "license", "version", "property", "update_time")}
        if source.get("record_id"):
            projected["source_ref"] = ref("source", source["record_id"])
        sources.append(projected)
    return {
        "slot": n, "lead_ref": lead_ref(row), "source_audit": ref("audit", row["id"]),
        "category": receipt["category"], "website": page_url(row["website_url"]),
        **{k:row[k] for k in ("name", "city", "primary_category", "collected_at", "source_provider",
                              "source_data_version", "license_id", "attribution", "applicable_licenses")},
        "source_provenance": {"provider": PROVIDER, "release": RELEASE,
                              "source_datasets": row["source_provenance"]["source_datasets"],
                              "sources": sources, "collection_method": "Archived Overture Places pilot, limited projection"},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for phase in ("phase2", "phase2b", "recheck"):
        parser.add_argument("--" + phase, required=True, type=Path)
    args = parser.parse_args()
    history, records = {}, []
    for phase, original in (("phase2", args.phase2), ("phase2b", args.phase2b)):
        previous = json.loads((ROOT / "docs/engineering/evidence" / phase / "website-audit-pilot.json").read_text())
        with copied_cluster(original) as (folder, read):
            receipts = json.loads((folder / "real-website-audit-pilot.json").read_text())["sampled_audits"]
            rows = {row["id"]: row for row in read(READ_AUDITS)}
            worker = (folder / "worker.log").read_text(errors="replace")
            require(len(previous["audits"]) == len(receipts) == len(rows) == 12, "different_population")
            history[phase] = []
            for n, (saved, receipt) in enumerate(zip(previous["audits"], receipts), 1):
                row = rows.pop(receipt["audit_id"])
                require(all(receipt[k] == saved[k] for k in ("category", "duration_ms", "audit_status", "finding_count"))
                        and page_url(receipt["provider_website_url"]) == saved["provider_website_url"], "wrong_run")
                result = audit_snapshot(row, receipt, cohort="historical-" + phase, slot=n, worker_log=worker, legacy=True)
                history[phase].append(result)
                if phase == "phase2b":
                    records.append(pinned_record(n, row, receipt))
    with copied_cluster(args.recheck) as (folder, read):
        worker = (folder / "worker.log").read_text(errors="replace")
        attempts = read("""SELECT id,category,location_id,status,error_code,places_fetched,started_at,completed_at,
                (SELECT count(*) FROM search_session_places WHERE session_id=s.id) AS memberships,
                round(extract(epoch FROM completed_at-started_at),3) AS elapsed_seconds
                FROM search_sessions s WHERE provider='overture_places' AND NOT mock_data_mode ORDER BY created_at""")
        require(len(attempts) == 2, "unexpected_recheck")
        for attempt in attempts:
            uid = attempt.pop("id")
            require(uid in worker and attempt["status"] == "failed" and attempt["error_code"] == "provider_timeout",
                    "unmatched_attempt")
            attempt.update(scan_ref=ref("scan",uid), worker_id_matched=True)
        history["provider_recheck"] = attempts
    notice = "docs/licenses/CDLA-Permissive-2.0.txt"
    manifest = {"cohort": COHORT, "release": RELEASE, "provider": PROVIDER, "notice": notice,
                "notice_sha256": hashlib.sha256((ROOT / notice).read_bytes()).hexdigest(),
                "selection": "All 12 Phase 2B preflight selections in recorded order, including all three partial results.",
                "records_sha256": digest(records), "records": records}
    PIN.parent.mkdir(parents=True, exist_ok=True)
    PUBLIC_EVIDENCE.mkdir(parents=True, exist_ok=True)
    for path, data in ((PIN, manifest), (PUBLIC_EVIDENCE / "historical-readback.json", history)):
        encoded = json.dumps(data, indent=2, sort_keys=True) + "\n"
        require(not path.exists() or path.read_text() == encoded, "refuse_to_replace_historical_artifact")
        path.write_text(encoded)
    load_cohort()
    print("Read back 24 historical audits, 2 provider attempts and 12 licensed pins.")


if __name__ == "__main__":
    main()
