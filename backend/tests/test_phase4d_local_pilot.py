"""Sanitized guard tests for the reusable local pilot startup command."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://127.0.0.1/readiness_test")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import phase4d_live_pilot_smoke
import local_pilot


class LocalPilotReadinessTests(unittest.TestCase):
    def private_config(self, root: Path) -> Path:
        path = root / "regional-db.env"
        path.write_text(
            "LEADMAP_REGIONAL_ADMIN_DATABASE_URL='postgresql+asyncpg://admin:secret@127.0.0.1:48471/leadmap_phase3g_pilot'\n"
            "LEADMAP_REGIONAL_INDEX_WRITER_DATABASE_URL='postgresql+asyncpg://writer:secret@127.0.0.1:48471/leadmap_phase3g_pilot'\n"
            "LEADMAP_REGIONAL_DATABASE_PORT=48471\n",
            encoding="utf-8",
        )
        path.chmod(0o600)
        return path

    def test_static_private_config_parser_never_executes_shell_expansions(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = self.private_config(Path(temporary))
            with patch.object(local_pilot, "PRIVATE_CONFIG", path):
                values = local_pilot._read_private_config()
            self.assertEqual(values["LEADMAP_REGIONAL_DATABASE_PORT"], "48471")
            self.assertIn("secret@127.0.0.1", values["LEADMAP_REGIONAL_ADMIN_DATABASE_URL"])

    def test_private_config_rejects_loose_permissions_and_symlinks(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = self.private_config(Path(temporary))
            path.chmod(0o644)
            with patch.object(local_pilot, "PRIVATE_CONFIG", path), self.assertRaises(local_pilot.ReadinessError):
                local_pilot._read_private_config()
            link = Path(temporary) / "linked.env"
            link.symlink_to(path)
            with patch.object(local_pilot, "PRIVATE_CONFIG", link), self.assertRaises(local_pilot.ReadinessError):
                local_pilot._read_private_config()

    def test_unsupported_host_blocks_before_database_or_provider_access(self):
        output = []
        with patch.object(local_pilot.platform, "system", return_value="Linux"), \
             patch.object(local_pilot.sys, "argv", ["local_pilot.py", "ready"]), \
             patch.object(local_pilot, "_run") as run, \
             patch.object(local_pilot, "_emit", side_effect=output.append):
            code = local_pilot.main()
        self.assertEqual(code, 2)
        self.assertEqual(output[0]["code"], "authorized_mac_unavailable")
        self.assertFalse(output[0]["query_started"])
        run.assert_not_called()


class LiveWebsiteAuditModeTests(unittest.TestCase):
    def test_live_website_audit_is_disabled_by_default(self):
        env = phase4d_live_pilot_smoke._website_audit_env(False)
        self.assertEqual(env["WEBSITE_AUDIT_ENABLED"], "false")
        self.assertEqual(env["WEBSITE_AUDIT_FIXTURE_MODE"], "false")
        self.assertEqual(env["LEADMAP_SKIP_LIVE_WEBSITE_AUDIT"], "true")

    def test_explicit_live_website_audit_uses_safe_live_mode(self):
        env = phase4d_live_pilot_smoke._website_audit_env(True)
        self.assertEqual(env["WEBSITE_AUDIT_ENABLED"], "true")
        self.assertEqual(env["WEBSITE_AUDIT_FIXTURE_MODE"], "false")
        self.assertNotIn("LEADMAP_SKIP_LIVE_WEBSITE_AUDIT", env)
        notes = phase4d_live_pilot_smoke._sanitize_result(
            {}, {}, include_live_website_audit=True
        )["measurement_notes"]
        self.assertIn("One permitted live website audit ran outside discovery timing.", notes)

    def test_progress_parser_keeps_only_allowlisted_bounded_events(self):
        output = b"\n".join([
            b"PROGRESS | fresh | scan_submitted | trial=1",
            b"PROGRESS | warm | completed | trial=5",
            b"PROGRESS | fresh | scan_submitted | trial=6",
            b"PROGRESS | unknown | scan_submitted | trial=1",
            b"raw private output is ignored",
        ])
        self.assertEqual(phase4d_live_pilot_smoke._progress_events(output), [
            {"phase": "fresh", "event": "scan_submitted", "trial": 1},
            {"phase": "warm", "event": "completed", "trial": 5},
        ])

    def test_preflight_failure_evidence_uses_a_distinct_attempt_name(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            evidence = root / "docs" / "engineering" / "evidence" / "phase4f"
            evidence.mkdir(parents=True)
            (evidence / "live-discovery-preflight-attempt-02.json").touch()
            (evidence / "live-discovery-preflight-attempt-01.json").touch()
            with patch.object(phase4d_live_pilot_smoke, "ROOT", root):
                self.assertEqual(phase4d_live_pilot_smoke._next_preflight_attempt_name(),
                                 "live-discovery-preflight-attempt-03.json")

    def test_start_action_never_reinitializes_or_stops_existing_database(self):
        with patch.object(local_pilot, "_database_running", side_effect=[False, True]), \
             patch.object(local_pilot, "_port_is_open", return_value=False), \
             patch.object(local_pilot, "_run", return_value=CompletedProcess([], 0, "started", "")) as run:
            result = local_pilot._safe_start()
        self.assertEqual(result, "started_existing_database")
        args = run.call_args.args[0]
        self.assertNotIn("initdb", args)
        self.assertNotIn("stop", args)
        self.assertIn("-h 127.0.0.1", args[args.index("-o") + 1])

    def test_start_action_refuses_an_unexpected_listener_on_the_reserved_port(self):
        with patch.object(local_pilot, "_database_running", return_value=False), \
             patch.object(local_pilot, "_port_is_open", return_value=True), \
             patch.object(local_pilot, "_run") as run, \
             self.assertRaisesRegex(local_pilot.ReadinessError, "expected_loopback_port_occupied"):
            local_pilot._safe_start()
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
