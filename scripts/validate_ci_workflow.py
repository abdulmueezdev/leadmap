#!/usr/bin/env python3
"""Apply LeadMap policy checks to the GitHub Actions workflow after actionlint."""
from pathlib import Path
import re
import sys


PINNED_ACTION = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+@[0-9a-f]{40}(?:\s+#.*)?$")


def validate_text(text):
    errors = []
    if "\t" in text:
        errors.append("tabs are prohibited in workflow YAML")
    push = re.search(r"(?ms)^  push:\s*\n(.*?)(?=^  [A-Za-z_][A-Za-z0-9_-]*:|\Z)", text)
    if not push:
        errors.append("push trigger is required")
    else:
        push_text = push.group(1)
        if not re.search(r"(?m)^\s+branches:\s*\[\s*['\"]?codex/phase\*['\"]?\s*\]\s*$", push_text):
            errors.append("push branches must include the codex/phase* development branch pattern")
        if re.search(r"(?m)^\s+tags\s*:", push_text):
            errors.append("push verification must not trigger on tags")
    if not re.search(r"(?ms)^  pull_request:\s*\n(?:(?!^  \w+:).)*?^\s+branches:\s*\[?\s*main\b", text):
        errors.append("pull requests to main must remain covered")
    if not re.search(r"(?m)^  workflow_dispatch:\s*$", text):
        errors.append("manual workflow dispatch must remain available")
    if not re.search(r"(?m)^permissions:\s*\n\s+contents:\s*read\s*$", text):
        errors.append("repository permissions must be limited to contents: read")
    if re.search(r"(?m)^\s+(?:write-all|actions|contents|checks|id-token):\s*(?:write|write-all)", text):
        errors.append("write permissions are not allowed in verification CI")
    uses = re.findall(r"(?m)^\s+(?:-\s+)?uses:\s*(.+?)\s*$", text)
    if not uses or any(not PINNED_ACTION.fullmatch(item) for item in uses):
        errors.append("every GitHub Action must be pinned to a full 40-character commit SHA")
    for required in ("npm run lint", "npm test", "npm run build", "alembic upgrade head", "alembic check",
                     "python -m unittest", "python -m compileall", "scripts/secret_audit.py --worktree"):
        if required not in text:
            errors.append(f"required CI check is missing: {required}")
    for service in ("postgres:16.11", "redis:7.4.2"):
        if service not in text:
            errors.append(f"disposable service image is missing: {service}")
    if "ci-only-placeholder-secret-key" not in text:
        errors.append("CI must use a placeholder-only test secret")
    if re.search(r"(?i)^\s*(?:SUPABASE|GOOGLE|OVERTURE)_.*(?:KEY|TOKEN|SECRET)\s*:", text, re.M):
        errors.append("external production/provider credentials are prohibited")
    return errors


def validate_file(path):
    return validate_text(Path(path).read_text(encoding="utf-8"))


if __name__ == "__main__":
    workflow = Path(sys.argv[1] if len(sys.argv) > 1 else ".github/workflows/ci.yml")
    failures = validate_file(workflow)
    if failures:
        for failure in failures:
            print(f"FAIL | {failure}", file=sys.stderr)
        raise SystemExit(1)
    print("PASS | workflow policy checks")
