"""Credentialless subprocess used by the manual regional index refresh command."""

from __future__ import annotations

import json
import resource
import sys
from typing import Any

from app.services.regional_discovery import RegionalIndexError
from app.services.regional_index_integrity import json_safe
from app.services.regional_ingestion import iter_lahore_record_batches


def _emit(value: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(json_safe(value), separators=(",", ":"), ensure_ascii=True, allow_nan=False) + "\n")
    sys.stdout.flush()


def main() -> int:
    if len(sys.argv) != 2:
        _emit({"kind": "error", "code": "regional_index_worker_arguments_invalid", "metadata": {}})
        return 2
    release = sys.argv[1]
    # The manager creates this 0700 location on the encrypted local volume.
    from pathlib import Path
    import os

    if hasattr(resource, "RLIMIT_CORE"):
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    working_directory = Path(os.environ["TMPDIR"])
    try:
        final_metrics: dict[str, Any] | None = None
        for records, metrics in iter_lahore_record_batches(release, working_directory):
            for record in records:
                _emit({"kind": "record", "record": record})
            if records:
                _emit({"kind": "batch_end"})
            final_metrics = metrics
        if final_metrics is None:
            raise RegionalIndexError("regional_index_worker_response_invalid")
        final_metrics["query_completed"] = True
        _emit({"kind": "metrics", "metrics": final_metrics})
        return 0
    except RegionalIndexError as exc:
        safe_keys = {"candidate_limit", "release", "selected_file_count", "schema_version",
                     "candidate_count", "policy_rejected", "duplicates_removed", "duration_seconds"}
        metadata = {key: value for key, value in exc.metadata.items() if key in safe_keys}
        _emit({"kind": "error", "code": exc.code, "metadata": metadata})
        return 1
    except BaseException:
        _emit({"kind": "error", "code": "regional_index_worker_failed", "metadata": {}})
        return 1


if __name__ == "__main__":  # pragma: no cover - exercised as an owned process
    raise SystemExit(main())
