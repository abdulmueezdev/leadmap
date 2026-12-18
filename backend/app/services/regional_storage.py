"""Fail-closed physical storage checks for the local Lahore pilot.

The checks resolve each retained-data path and compare its device identity with
the live FileVault-protected APFS data volume. A directory prefix is never
treated as encryption evidence. Time Machine exclusions are inspected but
never changed by this module.
"""

from __future__ import annotations

import os
import plistlib
import platform
import re
import stat
import subprocess
from pathlib import Path
from typing import Any


DATA_VOLUME = Path("/System/Volumes/Data")
PILOT_ROOT = Path.home() / "Library/Application Support/LeadMap/phase3g-pilot"
PILOT_PATHS = {
    "database": PILOT_ROOT / "database" / "pgdata",
    "wal": PILOT_ROOT / "database" / "pgdata" / "pg_wal",
    "temporary": PILOT_ROOT / "database" / "pgdata" / "base",
    "socket": PILOT_ROOT / "database" / "socket",
    "stage": PILOT_ROOT / "stage",
    "logs": PILOT_ROOT / "logs",
    "credentials": PILOT_ROOT / "credentials",
}


def _run(argv: list[str], timeout: float = 4.0) -> subprocess.CompletedProcess[bytes] | None:
    try:
        return subprocess.run(
            argv, capture_output=True, timeout=timeout, check=False,
            env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def mac_volume_facts(volume_root: Path = DATA_VOLUME) -> dict[str, Any]:
    """Return only device attributes needed to establish encrypted storage."""
    if platform.system() != "Darwin":
        return {"platform_supported": False, "filevault": False, "internal_apfs": False,
                "volume_uuid": None, "device": None, "device_number": None}
    fv = _run(["/usr/bin/fdesetup", "status"])
    info = _run(["/usr/sbin/diskutil", "info", "-plist", str(volume_root)])
    props: dict[str, Any] = {}
    if info is not None and info.returncode == 0:
        try:
            parsed = plistlib.loads(info.stdout)
            if isinstance(parsed, dict):
                props = parsed
        except (ValueError, plistlib.InvalidFileException):
            props = {}
    try:
        device_number = os.stat(volume_root).st_dev
    except OSError:
        device_number = None
    filevault = bool(
        fv is not None and fv.returncode == 0
        and b"FileVault is On." in fv.stdout
        and props.get("FileVault") is True
    )
    internal_apfs = bool(
        props.get("Internal") is True
        and str(props.get("FilesystemType", "")).casefold() == "apfs"
        and props.get("MountPoint") == str(volume_root)
        and isinstance(props.get("VolumeUUID"), str)
        and isinstance(props.get("DeviceIdentifier"), str)
        and device_number is not None
    )
    return {
        "platform_supported": True,
        "filevault": filevault,
        "internal_apfs": internal_apfs,
        "volume_uuid": props.get("VolumeUUID") if internal_apfs else None,
        "device": props.get("DeviceIdentifier") if internal_apfs else None,
        "device_number": device_number if internal_apfs else None,
    }


def _directory_facts(path: Path | None, expected_device: int) -> dict[str, Any]:
    if path is None:
        return {"configured": False, "exists": True, "same_volume": True,
                "private_permissions": True, "symlink_free": True}
    try:
        if path.is_symlink() or not path.is_dir():
            return {"configured": True, "exists": path.exists(), "same_volume": False,
                    "private_permissions": False, "symlink_free": False}
        resolved = path.resolve(strict=True)
        details = resolved.stat()
        return {
            "configured": True,
            "exists": True,
            "same_volume": details.st_dev == expected_device,
            "private_permissions": stat.S_IMODE(details.st_mode) & 0o077 == 0,
            "symlink_free": resolved == path.absolute(),
        }
    except OSError:
        return {"configured": True, "exists": False, "same_volume": False,
                "private_permissions": False, "symlink_free": False}


def _file_facts(path: Path) -> dict[str, bool]:
    try:
        if path.is_symlink() or not path.is_file():
            return {"exists": False, "private_permissions": False, "same_owner": False}
        details = path.stat()
        return {
            "exists": True,
            "private_permissions": stat.S_IMODE(details.st_mode) & 0o077 == 0,
            "same_owner": details.st_uid == os.getuid(),
        }
    except OSError:
        return {"exists": False, "private_permissions": False, "same_owner": False}


def _time_machine_facts(pilot_root: Path) -> dict[str, Any]:
    destination = _run(["/usr/bin/tmutil", "destinationinfo"])
    snapshots = _run(["/usr/bin/tmutil", "listlocalsnapshots", str(DATA_VOLUME)])
    excluded = _run(["/usr/bin/tmutil", "isexcluded", str(pilot_root)])
    destination_text = destination.stdout.decode("utf-8", "replace") if destination else ""
    snapshot_text = snapshots.stdout.decode("utf-8", "replace") if snapshots else ""
    exclusion_text = excluded.stdout.decode("utf-8", "replace") if excluded else ""
    no_destinations = bool(destination and destination.returncode == 0
                           and "No destinations configured." in destination_text)
    snapshot_count = (
        sum(1 for line in snapshot_text.splitlines()
            if re.search(r"com\.apple\.TimeMachine\.", line))
        if snapshots and snapshots.returncode == 0 else None
    )
    is_excluded = bool(excluded and excluded.returncode == 0 and "[Excluded]" in exclusion_text)
    included = bool(excluded and excluded.returncode == 0 and "[Included]" in exclusion_text)
    return {
        "destination_status": "none_configured" if no_destinations else "configured_or_unverified",
        "local_snapshot_count": snapshot_count,
        "pilot_directory_excluded": is_excluded,
        "pilot_directory_included": included,
        "checks_available": bool(destination and snapshots and excluded),
    }


def verify_pilot_storage(
    paths: dict[str, Path | None] | None = None,
    *,
    credential_files: tuple[Path, ...] = (),
    pilot_root: Path = PILOT_ROOT,
    backup_path: Path | None = None,
    expected_volume_uuid: str | None = None,
) -> dict[str, Any]:
    """Return sanitized physical-storage and retained-copy readiness facts."""
    volume = mac_volume_facts()
    try:
        root_device = volume.get("device_number")
        root_ok = (root_device is not None
                   and DATA_VOLUME.resolve(strict=True).stat().st_dev == root_device)
    except OSError:
        root_ok = False
    volume_matches = expected_volume_uuid is None or volume.get("volume_uuid") == expected_volume_uuid
    checked_paths = {
        name: _directory_facts(path, int(root_device or -1))
        for name, path in (PILOT_PATHS if paths is None else paths).items()
    }
    if backup_path is not None:
        checked_paths["manual_backup"] = _directory_facts(backup_path, int(root_device or -1))
    checked_files = {str(index): _file_facts(path) for index, path in enumerate(credential_files)}
    directories_ok = bool(checked_paths) and all(
        facts["exists"] and facts["same_volume"] and facts["private_permissions"]
        and facts["symlink_free"]
        for facts in checked_paths.values()
    )
    files_ok = all(
        facts["exists"] and facts["private_permissions"] and facts["same_owner"]
        for facts in checked_files.values()
    )
    tm = _time_machine_facts(pilot_root)
    no_retained_copies = bool(
        tm["checks_available"]
        and tm["destination_status"] == "none_configured"
        and tm["local_snapshot_count"] == 0
        and tm["pilot_directory_excluded"]
        and backup_path is None
    )
    storage_ok = bool(
        volume["filevault"] and volume["internal_apfs"] and root_ok
        and volume_matches and directories_ok and files_ok
    )
    return {
        "filevault_status": "verified" if volume["filevault"] else "unverified",
        "volume_status": "verified" if volume["internal_apfs"] and root_ok and volume_matches else "unverified",
        "directory_checks": checked_paths,
        "credential_file_count": len(checked_files),
        "credential_files_private": files_ok,
        "all_pilot_paths_private_on_volume": directories_ok,
        "backup_status": tm,
        "manual_backup_status": "none_configured" if backup_path is None else "configured",
        "storage_status": "verified" if storage_ok else "unverified",
        "retention_copy_status": "verified" if no_retained_copies else "blocked",
        "volume_uuid": volume.get("volume_uuid") if storage_ok else None,
        "device": volume.get("device") if storage_ok else None,
        "device_number": root_device if storage_ok else None,
        "data_directory_attestation_ready": storage_ok and no_retained_copies,
    }


def pilot_storage_status() -> tuple[bool, str]:
    """Storage callback shared by availability and retained-copy access gates."""
    facts = verify_pilot_storage()
    ready = facts["storage_status"] == "verified" and facts["retention_copy_status"] == "verified"
    return ready, "verified" if ready else "storage_unverified"
