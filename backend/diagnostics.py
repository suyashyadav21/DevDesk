"""Application Diagnostics & Maintenance Center (DevDesk v3.6.0).

Bounded, read-only local checks and sanitized diagnostic report generation.
Never exposes credentials, tokens, or sensitive environment variables.
"""

from __future__ import annotations

import os
import platform
import re
import shutil
import sqlite3
import time
from pathlib import Path
from typing import Any

from .backup import list_backups
from .config import APP_NAME, APP_VERSION, ASSETS_DIR, BASE_DIR, FRONTEND_DIR, SCHEMA_VERSION
from .sysmon import _get_process_memory


def _redact_user_path(raw: str) -> str:
    """Replace user profile folder prefix with %USERPROFILE% in exported reports."""
    home = os.environ.get("USERPROFILE") or ""
    if home and raw.lower().startswith(home.lower()):
        return "%USERPROFILE%" + raw[len(home):]
    return re.sub(r"(?i)([A-Z]:\\Users\\)([^\\]+)", r"\1<user>", raw)


def run_diagnostics(
    *,
    db_path: Path,
    backup_dir: Path,
    port: int,
    started_at: float,
    db_schema_version: int,
) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    # 1. SQLite integrity check
    integrity_ok = False
    integrity_detail = ""
    fk_ok = False
    fk_detail = ""
    try:
        conn = sqlite3.connect(str(db_path), timeout=5.0)
        try:
            row = conn.execute("PRAGMA integrity_check").fetchone()
            integrity_ok = bool(row and str(row[0]).lower() == "ok")
            integrity_detail = str(row[0]) if row else "No result"
            fk_rows = conn.execute("PRAGMA foreign_key_check").fetchall()
            fk_ok = len(fk_rows) == 0
            fk_detail = "OK" if fk_ok else f"{len(fk_rows)} violation(s)"
        finally:
            conn.close()
    except Exception as exc:
        integrity_detail = str(exc)
        fk_detail = str(exc)

    checks.append({"id": "sqlite_integrity", "label": "SQLite Integrity Check", "ok": integrity_ok, "detail": integrity_detail})
    checks.append({"id": "sqlite_fk", "label": "Foreign-Key Consistency", "ok": fk_ok, "detail": fk_detail})

    # 2. Required application files
    required = [BASE_DIR / "run.bat", FRONTEND_DIR / "index.html", FRONTEND_DIR / "js" / "app.js", ASSETS_DIR / "favicon.svg"]
    missing = [p.name for p in required if not p.exists()]
    checks.append({"id": "required_files", "label": "Required Application Files", "ok": not missing, "detail": "All present" if not missing else f"Missing: {', '.join(missing)}"})

    # 3. Data directory accessibility
    data_dir = db_path.parent
    data_ok = data_dir.exists() and data_dir.is_dir() and os.access(str(data_dir), os.R_OK | os.W_OK)
    checks.append({"id": "data_dir", "label": "Data Directory Accessible", "ok": data_ok, "detail": "Readable & writable" if data_ok else "Inaccessible"})

    # 4. Free disk space
    free_bytes = 0
    try:
        free_bytes = int(shutil.disk_usage(str(data_dir)).free)
        disk_ok = free_bytes > 100 * 1024 * 1024
        disk_detail = f"{round(free_bytes / (1024 ** 3), 2)} GB free"
    except OSError as exc:
        disk_ok = False
        disk_detail = str(exc)
    checks.append({"id": "disk_space", "label": "Disk Space (>100 MB)", "ok": disk_ok, "detail": disk_detail})

    # 5. Backups availability
    backups = list_backups(backup_dir)
    latest_bkp = backups[0] if backups else None
    checks.append({"id": "backups", "label": "Backup Availability", "ok": bool(backups), "detail": f"{len(backups)} backup(s) available" if backups else "No backups yet"})

    db_size = db_path.stat().st_size if db_path.exists() else 0
    mem_bytes = _get_process_memory()

    info = {
        "app": APP_NAME,
        "version": APP_VERSION,
        "schema_version": db_schema_version,
        "expected_schema": SCHEMA_VERSION,
        "python_version": platform.python_version(),
        "os": f"{platform.system()} {platform.release()}",
        "uptime_sec": round(time.time() - started_at, 1),
        "pid": os.getpid(),
        "port": port,
        "app_dir": str(BASE_DIR),
        "data_dir": str(data_dir),
        "db_size_bytes": db_size,
        "backup_count": len(backups),
        "latest_backup": latest_bkp["filename"] if latest_bkp else None,
        "backend_memory_bytes": mem_bytes,
    }

    report_lines = [
        f"# {APP_NAME} Diagnostic Report (Sanitized)",
        f"- **Version:** {APP_VERSION} (schema v{db_schema_version})",
        f"- **Python:** {info['python_version']}",
        f"- **OS:** {info['os']}",
        f"- **Uptime:** {info['uptime_sec']}s | **PID:** {info['pid']} | **Port:** {info['port']}",
        f"- **App Dir:** `{_redact_user_path(info['app_dir'])}`",
        f"- **Database Size:** {db_size:,} bytes | **Backups:** {len(backups)}",
        f"- **Backend RAM:** {round(mem_bytes / 1048576, 1)} MB" if mem_bytes else "- **Backend RAM:** Unavailable",
        "",
        "## Checks",
        *[f"- [{'PASS' if c['ok'] else 'WARN'}] **{c['label']}**: {c['detail']}" for c in checks],
        "",
        "_Generated locally. Review before sharing. No credentials or environment variables are included._",
    ]

    return {
        "info": info,
        "checks": checks,
        "sanitized_report": "\n".join(report_lines),
        "checked_at": time.time(),
    }


def verify_backup_file(backup_path: Path) -> dict[str, Any]:
    if not backup_path.exists() or not backup_path.is_file():
        return {"ok": False, "detail": "Backup file not found."}
    try:
        conn = sqlite3.connect(str(backup_path), timeout=5.0)
        try:
            row = conn.execute("PRAGMA integrity_check").fetchone()
            ok = bool(row and str(row[0]).lower() == "ok")
            return {"ok": ok, "detail": str(row[0]) if row else "Unknown"}
        finally:
            conn.close()
    except Exception as exc:
        return {"ok": False, "detail": str(exc)}
