"""Local Development Environment Inspector (read-only, bounded timeouts, cached).

Never installs, upgrades, or reconfigures tools. Never exposes sensitive env vars.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import threading
import time
from typing import Any

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

TOOL_SPECS = [
    ("python", "Python", ["python", "--version"]),
    ("git", "Git", ["git", "--version"]),
    ("node", "Node.js", ["node", "--version"]),
    ("npm", "npm", ["npm", "--version"]),
    ("pnpm", "pnpm", ["pnpm", "--version"]),
    ("yarn", "Yarn", ["yarn", "--version"]),
    ("rustc", "Rust (rustc)", ["rustc", "--version"]),
    ("cargo", "Cargo", ["cargo", "--version"]),
    ("java", "Java", ["java", "-version"]),
    ("flutter", "Flutter", ["flutter", "--version"]),
    ("dart", "Dart", ["dart", "--version"]),
    ("cmake", "CMake", ["cmake", "--version"]),
    ("docker", "Docker", ["docker", "--version"]),
    ("powershell", "PowerShell", ["powershell", "-NoProfile", "-Command", "$PSVersionTable.PSVersion.ToString()"]),
    ("code", "VS Code", ["code", "--version"]),
    ("nvidia-smi", "NVIDIA SMI", ["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"]),
]

_cache_lock = threading.RLock()
_env_cache: dict[str, Any] = {"checked_at": None, "tools": []}


def _probe_tool(tool_id: str, label: str, args: list[str]) -> dict[str, Any]:
    exe = shutil.which(args[0])
    if not exe:
        return {
            "id": tool_id,
            "name": label,
            "installed": False,
            "version": None,
            "path": None,
        }
    try:
        proc = subprocess.run(
            [exe, *args[1:]],
            shell=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=3,
            creationflags=CREATE_NO_WINDOW,
        )
        raw = (proc.stdout or proc.stderr or "").strip()
        first_line = raw.splitlines()[0].strip() if raw else ""
        return {
            "id": tool_id,
            "name": label,
            "installed": True,
            "version": first_line[:90] if first_line else "Installed",
            "path": exe,
        }
    except subprocess.TimeoutExpired:
        return {"id": tool_id, "name": label, "installed": True, "version": "Version check timed out", "path": exe}
    except OSError:
        return {"id": tool_id, "name": label, "installed": False, "version": None, "path": None}


def inspect_environment(*, force: bool = False) -> dict[str, Any]:
    with _cache_lock:
        if not force and _env_cache["checked_at"] and (time.time() - _env_cache["checked_at"]) < 120:
            return dict(_env_cache)

    tools = [_probe_tool(tid, label, args) for tid, label, args in TOOL_SPECS]
    result = {
        "checked_at": time.time(),
        "tools": tools,
        "installed_count": sum(1 for t in tools if t["installed"]),
        "total_count": len(tools),
        "note": "Read-only inspection of tools on PATH. Sensitive environment variables are never exposed.",
    }
    with _cache_lock:
        _env_cache.update(result)
    return result
