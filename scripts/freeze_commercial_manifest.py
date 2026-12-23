#!/usr/bin/env python3
"""Write a rights-checked, pre-review commercial manifest once under private_review/."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.commercial_manifest import write_immutable_manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_json", type=Path, help="Private enrollment and frozen-prediction JSON")
    parser.add_argument("output_manifest", type=Path, help="New file beneath private_review/")
    args = parser.parse_args()
    with args.input_json.open(encoding="utf-8") as handle:
        document = json.load(handle)
    manifest = write_immutable_manifest(document, args.output_manifest)
    print(json.dumps({
        "case_count": manifest["case_count"],
        "manifest_id": manifest["manifest_id"],
        "manifest_sha256": manifest["manifest_sha256"],
        "file_mode": "0400",
    }, sort_keys=True))


if __name__ == "__main__":
    main()
