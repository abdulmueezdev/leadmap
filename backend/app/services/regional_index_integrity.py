"""Canonical integrity hashes for permitted shared regional index entries."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Mapping
from uuid import UUID


def json_safe(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, tuple):
        return [json_safe(item) for item in value]
    if isinstance(value, list):
        return [json_safe(item) for item in value]
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    return value


def entry_payload(entry: Any, columns: list[str] | None = None) -> dict[str, Any]:
    if isinstance(entry, Mapping):
        values = dict(entry)
    elif columns is not None:
        values = {name: getattr(entry, name) for name in columns}
    else:
        values = dict(entry.__dict__)
    values.pop("record_sha256", None)
    values.pop("_sa_instance_state", None)
    return json_safe(values)


def entry_sha256(entry: Any, columns: list[str] | None = None) -> str:
    payload = entry_payload(entry, columns)
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def ordered_index_sha256(rows: list[tuple[str, str]]) -> str:
    digest = hashlib.sha256()
    for external_id, record_hash in rows:
        digest.update(external_id.encode("utf-8"))
        digest.update(b"\0")
        digest.update(record_hash.encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()
