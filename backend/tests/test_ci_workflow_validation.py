import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.validate_ci_workflow import validate_text


WORKFLOW = """name: test
on:
  push:
    branches: ['codex/phase*']
  pull_request:
    branches: [main]
  workflow_dispatch:
permissions:
  contents: read
jobs:
  verify:
    services:
      postgres: {image: postgres:16.11}
      redis: {image: redis:7.4.2}
    env:
      SECRET_KEY: ci-only-placeholder-secret-key
    steps:
      - uses: actions/checkout@0123456789abcdef0123456789abcdef01234567
      - run: npm run lint && npm test && npm run build
      - run: alembic upgrade head && alembic check && python -m unittest && python -m compileall
      - run: python scripts/secret_audit.py --worktree
"""


class CIWorkflowValidationTests(unittest.TestCase):
    def test_valid_future_branch_policy_passes(self):
        self.assertEqual(validate_text(WORKFLOW), [])

    def test_exact_branch_pin_does_not_cover_future_development_branches(self):
        errors = validate_text(WORKFLOW.replace("codex/phase*", "codex/phase3d-validation-readiness"))
        self.assertTrue(any("branch pattern" in error for error in errors))

    def test_unpinned_action_is_rejected(self):
        errors = validate_text(WORKFLOW.replace("@0123456789abcdef0123456789abcdef01234567", "@v6"))
        self.assertTrue(any("pinned to a full" in error for error in errors))

    def test_write_permissions_are_rejected(self):
        errors = validate_text(WORKFLOW.replace("contents: read", "contents: write"))
        self.assertTrue(any("contents: read" in error for error in errors))
        self.assertTrue(any("write permissions" in error for error in errors))

    def test_production_provider_credentials_are_rejected(self):
        errors = validate_text(WORKFLOW.replace("SECRET_KEY: ci-only-placeholder-secret-key", "SUPABASE_SERVICE_ROLE_KEY: arbitrary"))
        self.assertTrue(any("production/provider credentials" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
