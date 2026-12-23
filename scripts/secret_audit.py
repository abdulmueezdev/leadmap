#!/usr/bin/env python3
"""Redacted scan of the LeadMap worktree and reachable Git blobs."""

from __future__ import annotations

import argparse
import os
import re
from collections.abc import Callable
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_SCAN_BYTES = 32 * 1024 * 1024
SKIP_DIRS = {
    ".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", ".tox", "coverage", ".toolchains",
}

TOKEN_PATTERNS = (
    ("private_key", re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("compact_jwt", re.compile(rb"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    ("google_api_key", re.compile(rb"AIza[0-9A-Za-z_-]{30,}")),
    ("supabase_secret_key", re.compile(rb"sb_secret_[A-Za-z0-9_-]{20,}")),
    ("github_token", re.compile(rb"\bgh[pousr]_[A-Za-z0-9_]{30,}")),
    ("aws_access_key", re.compile(rb"\bAKIA[0-9A-Z]{16}\b")),
    ("slack_token", re.compile(rb"\bxox[baprs]-[A-Za-z0-9-]{20,}")),
    ("stripe_secret_key", re.compile(rb"\bsk_(?:live|test)_[A-Za-z0-9]{20,}")),
)

EMAIL = re.compile(
    rb"(?i)\b[A-Z0-9._%+-]+@(?!(?:example\.(?:com|org|net)|localhost)\b)"
    rb"[A-Z0-9.-]+\.[A-Z]{2,}\b"
)
DATABASE_URL_CREDENTIAL = re.compile(
    rb"(?i)(?:postgres(?:ql)?|redis)://[^\s/:@]+:[^\s/@]+@[^\s/]+"
)

SECRET_NAMES = (
    b"SUPABASE_SERVICE_ROLE_KEY", b"SERVICE_ROLE_KEY", b"SUPABASE_JWT_SECRET",
    b"JWT_SECRET", b"SECRET_KEY", b"ENCRYPTION_KEY", b"PRIVATE_KEY",
    b"DATABASE_PASSWORD", b"POSTGRES_PASSWORD", b"REDIS_PASSWORD",
    b"GOOGLE_PLACES_API_KEY", b"GOOGLE_API_KEY", b"AWS_SECRET_ACCESS_KEY",
    b"NPM_TOKEN", b"API_TOKEN", b"ACCESS_TOKEN", b"TARGET_USER_PASSWORD",
    b"PASSWORD",
)
ASSIGNMENT = re.compile(
    rb"(?im)(?<![A-Za-z0-9_])(?P<name>" + b"|".join(SECRET_NAMES) +
    rb")[ \t]*[:=][ \t]*(?P<rhs>\"(?:\\.|[^\"\\])*\"|\'(?:\\.|[^\'\\])*\'|[^ \t\r\n,;)}]+)"
)

SAFE_MARKERS = (
    b"${", b"$env:", b"process.env", b"os.environ", b"os.getenv", b"settings.",
    b"config.", b"field(", b"secretstr", b"your-", b"<replace", b"<your",
    b"change-me", b"changeme", b"example", b"placeholder", b"redacted", b"test-only",
    b"test_secret", b"test-secret", b"unit-test", b"mock-only", b"mock-",
    b"test-", b"fake-only",
    b"rsa.generate", b"none", b"null",
)
REFERENCE_PREFIXES = (
    b"$", b"%", b"os.", b"process.", b"settings.", b"config.", b"field(",
    b"secretstr", b"rsa.", b"none", b"null", b"true", b"false",
)
HIGH_PRIVILEGE_NAMES = {
    b"SUPABASE_SERVICE_ROLE_KEY", b"SERVICE_ROLE_KEY", b"SUPABASE_JWT_SECRET",
    b"JWT_SECRET", b"SECRET_KEY", b"ENCRYPTION_KEY", b"PRIVATE_KEY",
    b"DATABASE_PASSWORD", b"POSTGRES_PASSWORD", b"REDIS_PASSWORD",
    b"GOOGLE_PLACES_API_KEY", b"GOOGLE_API_KEY", b"AWS_SECRET_ACCESS_KEY",
    b"NPM_TOKEN", b"API_TOKEN", b"TARGET_USER_PASSWORD",
}
GENERIC_NAMES = {b"ACCESS_TOKEN", b"PASSWORD"}


def _is_env_file(path: str) -> bool:
    name = Path(path).name
    return name == ".env" or name.startswith(".env.") or name.endswith(".env")


def _unquote(rhs: bytes) -> tuple[bytes, bool]:
    rhs = rhs.strip()
    if len(rhs) >= 2 and rhs[:1] in (b"'", b'"') and rhs[-1:] == rhs[:1]:
        return rhs[1:-1], True
    return rhs, False


def _safe_value(path: str, name: bytes, rhs: bytes) -> bool:
    value, quoted = _unquote(rhs)
    normalized = value.strip().lower()
    if not normalized:
        return True
    if any(marker in normalized for marker in SAFE_MARKERS):
        return True
    if normalized.startswith(REFERENCE_PREFIXES):
        return True
    return False


def _assignment_is_finding(path: str, name: bytes, rhs: bytes) -> bool:
    value, quoted = _unquote(rhs)
    if not value.strip() or _safe_value(path, name, rhs):
        return False
    if _is_env_file(path):
        return True
    if name in HIGH_PRIVILEGE_NAMES:
        return quoted and len(value) >= 8
    if name in GENERIC_NAMES:
        # Password and access-token fields are common application data. Flag
        # only long literal values, while always scanning environment files.
        return quoted and len(value) >= 20
    return False


def _scan_blob(path: str, data: bytes, origin: str,
               on_match: Callable[[str, bytes], None] | None = None) -> list[tuple[str, str, int]]:
    if len(data) > MAX_SCAN_BYTES or b"\x00" in data:
        return []
    findings: list[tuple[str, str, int]] = []
    for label, pattern in TOKEN_PATTERNS:
        for match in pattern.finditer(data):
            line = data.count(b"\n", 0, match.start()) + 1
            findings.append((origin, label, line))
            if on_match:
                on_match(label, match.group(0))
    for label, pattern in (
        ("database_url_credential", DATABASE_URL_CREDENTIAL),
        ("personal_email_candidate", EMAIL),
    ):
        for match in pattern.finditer(data):
            line = data.count(b"\n", 0, match.start()) + 1
            findings.append((origin, label, line))
            if on_match:
                on_match(label, match.group(0))
    for match in ASSIGNMENT.finditer(data):
        name = match.group("name").upper()
        rhs = match.group("rhs")
        if _assignment_is_finding(path, name, rhs):
            line = data.count(b"\n", 0, match.start()) + 1
            findings.append((origin, "credential_assignment", line))
            if on_match:
                on_match("credential_assignment", _unquote(rhs)[0])
    return findings


def scan_worktree() -> list[tuple[str, str, int]]:
    findings: list[tuple[str, str, int]] = []
    for current, dirs, files in os.walk(ROOT, followlinks=False):
        dirs[:] = [
            name for name in dirs
            if name not in SKIP_DIRS and not name.startswith(".venv")
        ]
        current_path = Path(current)
        for filename in files:
            path = current_path / filename
            try:
                if path.stat().st_size > MAX_SCAN_BYTES:
                    continue
                data = path.read_bytes()
            except OSError:
                continue
            relative = str(path.relative_to(ROOT))
            findings.extend(_scan_blob(relative, data, f"worktree:{relative}"))
    return findings


def scan_staged() -> list[tuple[str, str, int]]:
    """Scan blobs currently recorded in the Git index, including staged-only content."""
    try:
        entries = subprocess.check_output(
            ["git", "ls-files", "--stage", "-z"], cwd=ROOT,
            stderr=subprocess.DEVNULL,
        ).split(b"\x00")
    except (OSError, subprocess.CalledProcessError):
        return [("git-index-unavailable", "scan_error", 0)]

    findings: list[tuple[str, str, int]] = []
    for entry in entries:
        if not entry:
            continue
        try:
            metadata, raw_path = entry.split(b"\t", 1)
            _mode, raw_object_id, _stage = metadata.split()
            path = raw_path.decode("utf-8", errors="replace")
            object_id = raw_object_id.decode("ascii")
            object_type = subprocess.check_output(
                ["git", "cat-file", "-t", object_id], cwd=ROOT,
                stderr=subprocess.DEVNULL,
            ).decode("ascii", errors="replace").strip()
            if object_type != "blob":
                continue
            data = subprocess.check_output(
                ["git", "cat-file", "blob", object_id], cwd=ROOT,
                stderr=subprocess.DEVNULL,
            )
        except (OSError, subprocess.CalledProcessError, ValueError):
            return [("git-index-object-unavailable", "scan_error", 0)]
        findings.extend(_scan_blob(path, data, f"staged:{path}"))
    return findings


def scan_history(on_match: Callable[[str, bytes], None] | None = None) -> list[tuple[str, str, int]]:
    try:
        objects = subprocess.check_output(
            ["git", "rev-list", "--objects", "--all"], cwd=ROOT,
            stderr=subprocess.DEVNULL,
        ).decode("utf-8", errors="replace").splitlines()
    except (OSError, subprocess.CalledProcessError):
        return [("git-history-unavailable", "scan_error", 0)]

    findings: list[tuple[str, str, int]] = []
    seen: set[str] = set()
    unique = []
    for item in objects:
        parts = item.split(" ", 1)
        if len(parts) != 2 or parts[0] in seen:
            continue
        seen.add(parts[0])
        unique.append((parts[0], parts[1]))
    try:
        process = subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT,
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL)
        assert process.stdin is not None and process.stdout is not None
        for object_id, path in unique:
            process.stdin.write(object_id.encode("ascii") + b"\n")
            process.stdin.flush()
            header = process.stdout.readline().split()
            if len(header) != 3:
                continue
            size = int(header[2])
            data = process.stdout.read(size)
            process.stdout.read(1)  # cat-file record terminator
            if header[1] == b"blob" and len(data) == size:
                findings.extend(_scan_blob(path, data, f"history:{path}", on_match))
        process.stdin.close()
        process.wait()
    except (OSError, ValueError, BrokenPipeError):
        return findings or [("git-history-unavailable", "scan_error", 0)]
    return findings


def scan_outgoing(base: str, head: str = "HEAD") -> list[tuple[str, str, int]]:
    """Scan blobs reachable from head that are not reachable from base."""
    try:
        base_objects = subprocess.check_output(
            ["git", "rev-list", "--objects", base], cwd=ROOT,
            stderr=subprocess.DEVNULL,
        ).decode("utf-8", errors="replace").splitlines()
        head_objects = subprocess.check_output(
            ["git", "rev-list", "--objects", head], cwd=ROOT,
            stderr=subprocess.DEVNULL,
        ).decode("utf-8", errors="replace").splitlines()
    except (OSError, subprocess.CalledProcessError):
        return [("git-outgoing-range-unavailable", "scan_error", 0)]

    base_ids = {line.split(" ", 1)[0] for line in base_objects}
    outgoing: dict[str, str] = {}
    for line in head_objects:
        parts = line.split(" ", 1)
        object_id = parts[0]
        if object_id not in base_ids:
            outgoing.setdefault(object_id, parts[1] if len(parts) == 2 else object_id)

    findings: list[tuple[str, str, int]] = []
    for object_id, path in outgoing.items():
        try:
            object_type = subprocess.check_output(
                ["git", "cat-file", "-t", object_id], cwd=ROOT,
                stderr=subprocess.DEVNULL,
            ).decode("ascii", errors="replace").strip()
            if object_type != "blob":
                continue
            data = subprocess.check_output(
                ["git", "cat-file", "blob", object_id], cwd=ROOT,
                stderr=subprocess.DEVNULL,
            )
        except (OSError, subprocess.CalledProcessError):
            return [("git-outgoing-object-unavailable", "scan_error", 0)]
        findings.extend(_scan_blob(path, data, f"outgoing:{path}"))
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--worktree", action="store_true", help="scan current files only")
    scope.add_argument("--staged", action="store_true", help="scan blobs recorded in the Git index")
    scope.add_argument("--history", action="store_true", help="scan reachable Git blobs only")
    scope.add_argument("--outgoing-from", metavar="BASE", help="scan blobs newly reachable from HEAD relative to BASE")
    parser.add_argument("--head", default="HEAD", help="head revision for --outgoing-from (default: HEAD)")
    args = parser.parse_args()

    findings = (scan_worktree() if args.worktree else scan_staged() if args.staged else
                scan_history() if args.history else
                scan_outgoing(args.outgoing_from, args.head) if args.outgoing_from else
                scan_worktree() + scan_history())
    unique = sorted(set(findings))
    if unique:
        for origin, label, line in unique:
            suffix = f":{line}" if line else ""
            print(f"FINDING {origin}{suffix} category={label}")
        print(f"Secret audit: {len(unique)} redacted finding(s); values were not printed.")
        return 1

    scope_name = ("worktree" if args.worktree else "staged Git index" if args.staged else
                  "Git history" if args.history else
                  f"outgoing Git blobs from {args.outgoing_from} to {args.head}" if args.outgoing_from else
                  "worktree and Git history")
    print(f"Secret audit passed: {scope_name} scanned; no matches found.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
