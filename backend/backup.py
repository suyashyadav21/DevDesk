"""Consistent SQLite backup, JSON export, validation, and safe restore."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import APP_NAME, APP_VERSION, DEFAULT_BACKUP_DIR, SCHEMA_VERSION
from .security import SecurityError, is_path_within

REQUIRED_EXPORT_KEYS = {"settings", "projects", "tasks", "commands"}


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def create_sqlite_backup(
    db_path: Path,
    backup_dir: Path = DEFAULT_BACKUP_DIR,
    *,
    label: str = "manual",
    retention: int = 10,
) -> dict[str, Any]:
    """Create a consistent SQLite backup using sqlite3's online backup API."""
    backup_dir.mkdir(parents=True, exist_ok=True)
    safe_label = "".join(ch for ch in label if ch.isalnum() or ch in ("-", "_"))[:24] or "manual"
    filename = f"devdesk-{safe_label}-{_stamp()}.db"
    target = backup_dir / filename

    src = sqlite3.connect(str(db_path), timeout=10.0)
    dst = sqlite3.connect(str(target), timeout=10.0)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()

    prune_backups(backup_dir, retention=max(1, min(int(retention or 10), 50)))
    stat = target.stat()
    return {
        "filename": filename,
        "path": str(target),
        "size_bytes": stat.st_size,
        "created_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
    }


def classify_backup(filename: str) -> str:
    """Classify a backup filename as protected 'milestone' or auto-pruned 'rolling'."""
    low = filename.lower()
    if any(tok in low for tok in ("pre-v", "milestone", "protected", "baseline")):
        return "milestone"
    return "rolling"


def is_protected_backup(filename: str) -> bool:
    return classify_backup(filename) == "milestone"


def list_backups(backup_dir: Path = DEFAULT_BACKUP_DIR) -> list[dict[str, Any]]:
    if not backup_dir.exists():
        return []
    items: list[dict[str, Any]] = []
    for p in backup_dir.iterdir():
        if not p.is_file() or p.suffix.lower() not in (".db", ".json"):
            continue
        try:
            st = p.stat()
            btype = classify_backup(p.name)
            items.append(
                {
                    "filename": p.name,
                    "kind": "sqlite" if p.suffix.lower() == ".db" else "json",
                    "backup_type": btype,
                    "protected": btype == "milestone",
                    "size_bytes": st.st_size,
                    "created_at": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
                }
            )
        except OSError:
            continue
    items.sort(key=lambda x: x["created_at"], reverse=True)
    return items


def prune_backups(backup_dir: Path = DEFAULT_BACKUP_DIR, *, retention: int = 10) -> int:
    """Bound retention strictly to rolling backups; never delete milestone/pre-version backups."""
    if not backup_dir.exists():
        return 0
    files = [
        p for p in backup_dir.iterdir()
        if p.is_file() and p.suffix.lower() == ".db" and not is_protected_backup(p.name)
    ]
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    removed = 0
    for old in files[retention:]:
        try:
            old.unlink()
            removed += 1
        except OSError:
            continue
    return removed


def delete_backup_file(filename: str, backup_dir: Path = DEFAULT_BACKUP_DIR) -> bool:
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        raise SecurityError("Invalid backup filename.")
    target = (backup_dir / filename).resolve(strict=False)
    if not is_path_within(target, backup_dir.resolve(strict=False)):
        raise SecurityError("Backup path traversal blocked.")
    if not target.exists() or not target.is_file():
        return False
    target.unlink()
    return True


def build_json_export_payload(db_export: dict[str, Any]) -> dict[str, Any]:
    return {
        "app": APP_NAME,
        "app_version": APP_VERSION,
        "schema_version": SCHEMA_VERSION,
        "exported_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        **db_export,
    }


def validate_import_payload(payload: Any) -> dict[str, Any]:
    """Validate an imported JSON backup before preview or restore."""
    if not isinstance(payload, dict):
        raise ValueError("Backup payload must be a JSON object.")
    missing = REQUIRED_EXPORT_KEYS - set(payload.keys())
    if missing:
        raise ValueError(f"Backup is missing required sections: {', '.join(sorted(missing))}")
    if payload.get("app") and payload.get("app") != APP_NAME:
        raise ValueError("Backup file does not belong to DevDesk.")
    schema_v = payload.get("schema_version")
    if schema_v is not None:
        if not isinstance(schema_v, int) or schema_v > SCHEMA_VERSION:
            raise ValueError(f"Incompatible backup schema version: {schema_v}")

    for key in ("projects", "tasks", "commands"):
        if not isinstance(payload.get(key), list):
            raise ValueError(f"Section '{key}' must be a list.")
    if not isinstance(payload.get("settings"), dict):
        raise ValueError("Section 'settings' must be an object.")

    return {
        "valid": True,
        "app_version": payload.get("app_version", "1.0.0"),
        "schema_version": schema_v or 1,
        "exported_at": payload.get("exported_at"),
        "counts": {
            "settings": len(payload.get("settings", {})),
            "projects": len(payload.get("projects", [])),
            "tasks": len(payload.get("tasks", [])),
            "commands": len(payload.get("commands", [])),
            "milestones": len(payload.get("milestones", []) if isinstance(payload.get("milestones"), list) else []),
            "notes": len(payload.get("notes", []) if isinstance(payload.get("notes"), list) else []),
            "work_sessions": len(payload.get("work_sessions", []) if isinstance(payload.get("work_sessions"), list) else []),
            "handoff_history": len(payload.get("handoff_history", []) if isinstance(payload.get("handoff_history"), list) else []),
        },
    }
