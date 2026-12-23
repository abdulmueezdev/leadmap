"""Verify Phase 3B upgrade of a populated Phase 2C cluster in a disposable copy."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PG = ROOT/".toolchains/postgresql-16.16/bin"
PORT = 57546
REVISION = ("72c6d40e3ab1","8b73e0a4c1d9","c3a7f1d8b204")
AUDIT_TABLES = ("website_audits", "website_audit_pages", "website_findings",
                "website_recommendations", "website_contacts", "lead_scores")


def main():
    source = Path(sys.argv[1]).resolve()
    tmp_parent = Path(tempfile.gettempdir()).resolve()
    pgdata = source/"pgdata"
    assert source.parent == tmp_parent and source.name.startswith("leadmap-verify.")
    assert not (pgdata/"postmaster.pid").exists() and (pgdata/"PG_VERSION").read_text().strip() == "16"
    assert not any(path.is_symlink() for path in pgdata.rglob("*"))
    report = {}
    with tempfile.TemporaryDirectory(prefix="leadmap-phase3-upgrade-",dir="/private/tmp") as directory:
        copy = Path(directory)/"pgdata"
        shutil.copytree(pgdata,copy)
        copy.chmod(0o700)
        ctl = [str(PG/"pg_ctl"),"-D",str(copy)]
        psql = [str(PG/"psql"),"-X","-w","-h",directory,"-p",str(PORT),"-U","postgres","-d",
                "leadmap_e2e","-At","-v","ON_ERROR_STOP=1","-c"]

        def query(sql):
            return subprocess.check_output([*psql,sql],text=True).strip()

        def historical_projection(after_upgrade):
            output = {}
            for name in AUDIT_TABLES:
                projection = "to_jsonb(t)"
                if name == "website_audits" and after_upgrade:
                    projection += " - ARRAY['dispatched_at','received_at','heartbeat_at','attempt_id']::text[]"
                rows = query(f"SELECT coalesce(jsonb_agg({projection} ORDER BY id),'[]') FROM {name} t")
                output[name] = {"rows":len(json.loads(rows)),"sha256":hashlib.sha256(rows.encode()).hexdigest()}
            return output

        try:
            subprocess.run([*ctl,"-l",directory+"/postgres.log","-o",
                            f"-c listen_addresses='' -p {PORT} -k {directory}","start","-w"],check=True,
                           stdout=subprocess.DEVNULL)
            before = query("SELECT version_num FROM alembic_version")
            assert before == REVISION[0], "wrong baseline schema"
            historical = historical_projection(False)
            url = f"postgresql+asyncpg://leadmap_migrator@/leadmap_e2e?host={directory}&port={PORT}"
            args = [sys.executable,"-m","alembic","-c","alembic.ini"]
            opts = {"cwd":ROOT/"backend","env":{**os.environ,"DATABASE_URL":url,"ENVIRONMENT":"integration"},
                    "stdout":subprocess.DEVNULL,"stderr":subprocess.DEVNULL}
            subprocess.run([*args,"upgrade","head"],check=True,**opts)
            subprocess.run([*args,"check"],check=True,**opts)
            assert query("SELECT version_num FROM alembic_version") == REVISION[1]
            assert historical == historical_projection(True)
            rls = int(query("SELECT count(*) FROM pg_class WHERE relname LIKE 'qualification_%' "
                            "AND relkind='r' AND relrowsecurity AND relforcerowsecurity"))
            assert rls == 4
            report = {"source":"stopped Phase 2C pinned audit pilot copied to a private Unix-socket runtime",
                      "before":before,"after":REVISION[1],"historical_tables":historical,
                      "alembic_drift_exit":0,"preserved":True,"qualification_forced_rls_tables":rls,"exit_code":0}
        finally:
            if (copy/"postmaster.pid").exists():
                subprocess.run([*ctl,"stop","-m","fast","-w"],check=True,stdout=subprocess.DEVNULL)
    path = ROOT/"docs/engineering/evidence/phase3/populated-upgrade.json"
    path.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print("Populated Phase 2C upgrade and history checks passed.")


if __name__ == "__main__":
    main()
