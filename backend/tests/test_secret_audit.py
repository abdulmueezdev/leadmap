import sys
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts import secret_audit
from scripts.secret_audit import _scan_blob


class SecretAuditTests(unittest.TestCase):
    def test_optional_candidate_callback_receives_values_only_in_memory(self):
        key = b"SECRET_" + b"KEY="
        source = key + b"'" + (b"Z" * 24) + b"'\n"
        collected = []
        findings = _scan_blob("fixture.py", source, "history:fixture.py",
                              lambda category, candidate: collected.append((category, len(candidate))))
        self.assertEqual(findings, [("history:fixture.py", "credential_assignment", 1)])
        self.assertEqual(collected, [("credential_assignment", 24)])

    def test_example_value_is_not_reported(self):
        key = b"SECRET_" + b"KEY="
        findings = _scan_blob("fixture.py", key + b"'ci-only-placeholder-secret-key'\n", "history:fixture.py")
        self.assertEqual(findings, [])

    def test_outgoing_scan_finds_new_blob_without_rescanning_base_blobs(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.email", "fixture@example.org"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "Fixture"], cwd=repo, check=True)
            assignment = "SECRET_" + "KEY="
            (repo / "base.py").write_text(assignment + "'" + ("Z" * 24) + "'\n", encoding="utf-8")
            subprocess.run(["git", "add", "base.py"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-qm", "base fixture"], cwd=repo, check=True)
            base = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
            (repo / "outgoing.py").write_text(assignment + "'" + ("Y" * 24) + "'\n", encoding="utf-8")
            subprocess.run(["git", "add", "outgoing.py"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-qm", "outgoing fixture"], cwd=repo, check=True)
            with patch.object(secret_audit, "ROOT", repo):
                findings = secret_audit.scan_outgoing(base)
            self.assertEqual(findings, [("outgoing:outgoing.py", "credential_assignment", 1)])

    def test_outgoing_scan_is_empty_for_safe_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.email", "fixture@example.org"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "Fixture"], cwd=repo, check=True)
            (repo / "base.txt").write_text("base\n", encoding="utf-8")
            subprocess.run(["git", "add", "base.txt"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-qm", "base fixture"], cwd=repo, check=True)
            base = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
            (repo / "safe.txt").write_text("reviewed documentation\n", encoding="utf-8")
            subprocess.run(["git", "add", "safe.txt"], cwd=repo, check=True)
            subprocess.run(["git", "commit", "-qm", "safe outgoing fixture"], cwd=repo, check=True)
            with patch.object(secret_audit, "ROOT", repo):
                findings = secret_audit.scan_outgoing(base)
            self.assertEqual(findings, [])

    def test_staged_scan_reads_index_blob_even_when_worktree_differs(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            assignment = b"SECRET_" + b"KEY="
            (repo / "staged.py").write_bytes(assignment + b"'" + b"S" * 24 + b"'\n")
            subprocess.run(["git", "add", "staged.py"], cwd=repo, check=True)
            (repo / "staged.py").write_text("safe worktree version\n", encoding="utf-8")
            with patch.object(secret_audit, "ROOT", repo):
                findings = secret_audit.scan_staged()
            self.assertEqual(findings, [("staged:staged.py", "credential_assignment", 1)])


if __name__ == "__main__":
    unittest.main()
