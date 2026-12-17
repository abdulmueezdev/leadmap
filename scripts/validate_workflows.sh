#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="1.7.12"
case "$(uname -s):$(uname -m)" in
  Linux:x86_64) SUFFIX=linux_amd64; SHA=8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8 ;;
  Linux:aarch64|Linux:arm64) SUFFIX=linux_arm64; SHA=325e971b6ba9bfa504672e29be93c24981eeb1c07576d730e9f7c8805afff0c6 ;;
  Darwin:x86_64) SUFFIX=darwin_amd64; SHA=5b44c3bc2255115c9b69e30efc0fecdf498fdb63c5d58e17084fd5f16324c644 ;;
  Darwin:arm64) SUFFIX=darwin_arm64; SHA=aba9ced2dee8d27fecca3dc7feb1a7f9a52caefa1eb46f3271ea66b6e0e6953f ;;
  *) printf 'FAIL | unsupported actionlint platform %s:%s\n' "$(uname -s)" "$(uname -m)" >&2; exit 1 ;;
esac
WORK="$(mktemp -d "${TMPDIR:-/tmp}/leadmap-actionlint.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT
ARCHIVE="$WORK/actionlint.tar.gz"
URL="https://github.com/rhysd/actionlint/releases/download/v${VERSION}/actionlint_${VERSION}_${SUFFIX}.tar.gz"
if curl --fail --silent --show-error --location "$URL" --output "$ARCHIVE" 2>/dev/null; then
  if command -v shasum >/dev/null 2>&1; then
    ACTUAL="$(shasum -a 256 "$ARCHIVE" | awk '{print $1}')"
  else
    ACTUAL="$(sha256sum "$ARCHIVE" | awk '{print $1}')"
  fi
  [[ "$ACTUAL" == "$SHA" ]] || { printf 'FAIL | actionlint archive checksum mismatch\n' >&2; exit 1; }
  tar -xzf "$ARCHIVE" -C "$WORK" actionlint
  printf 'PASS | actionlint v%s archive checksum verified\n' "$VERSION"
  "$WORK/actionlint" -color "$ROOT/.github/workflows/ci.yml"
else
  if ! command -v ruby >/dev/null 2>&1; then
    printf 'FAIL | actionlint download unavailable and Ruby YAML parser is missing\n' >&2
    exit 1
  fi
  ruby -e 'require "yaml"; YAML.parse_file(ARGV.fetch(0))' "$ROOT/.github/workflows/ci.yml"
  printf 'PARTIAL | actionlint unavailable; workflow YAML syntax parsed with Ruby Psych\n'
fi
python3 "$ROOT/scripts/validate_ci_workflow.py" "$ROOT/.github/workflows/ci.yml"
