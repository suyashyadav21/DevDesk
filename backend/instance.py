"""Safe single-instance metadata & ownership verification for DevDesk.

Verifies an existing instance via its localhost /api/health endpoint before
reusing it. Never terminates unrelated processes and recovers cleanly from
stale instance files.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .config import APP_NAME, APP_VERSION, DEFAULT_DATA_DIR, HOST

DEFAULT_INSTANCE_FILE = DEFAULT_DATA_DIR / "devdesk.instance.json"


def verify_devdesk_health(port: int, timeout: float = 0.8) -> dict[str, Any] | None:
    """Return health payload only if localhost:port responds as a genuine DevDesk server."""
    if not port or port <= 0 or port > 65535:
        return None
    url = f"http://{HOST}:{port}/api/health"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, dict) and data.get("app") == APP_NAME and data.get("status") == "ok":
                return data
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return None
    return None


def read_instance_file(path: Path = DEFAULT_INSTANCE_FILE) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def detect_existing_instance(path: Path = DEFAULT_INSTANCE_FILE) -> dict[str, Any] | None:
    """Return active verified instance info, or clear stale lock file and return None."""
    meta = read_instance_file(path)
    if not meta:
        return None
    try:
        port = int(meta.get("port", 0))
    except (TypeError, ValueError):
        clear_instance_file(path)
        return None
    health = verify_devdesk_health(port)
    if health:
        return {"port": port, "url": f"http://{HOST}:{port}", "pid": meta.get("pid"), "health": health}
    # Stale metadata — remove safely without touching any process
    clear_instance_file(path)
    return None


def write_instance_file(port: int, path: Path = DEFAULT_INSTANCE_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "app": APP_NAME,
        "version": APP_VERSION,
        "pid": os.getpid(),
        "host": HOST,
        "port": int(port),
        "started_at": time.time(),
    }
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp.replace(path)


def clear_instance_file(path: Path = DEFAULT_INSTANCE_FILE) -> None:
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass
