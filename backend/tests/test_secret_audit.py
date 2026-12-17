import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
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


if __name__ == "__main__":
    unittest.main()
