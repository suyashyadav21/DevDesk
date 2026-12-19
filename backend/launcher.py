"""Safe Workspace Launcher using fixed executable allowlists and validated paths."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .actions import open_in_explorer, open_in_powershell
from .security import SecurityError, validate_directory_path


def detect_editors() -> list[dict[str, str]]:
    """Detect supported installed code editors without installing anything."""
    editors: list[dict[str, str]] = []
    candidates = [
        ("vscode", "VS Code", ["code", r"C:\Program Files\Microsoft VS Code\Code.exe"]),
        ("cursor", "Cursor", ["cursor"]),
        ("zed", "Zed", ["zed"]),
    ]
    for eid, label, probes in candidates:
        found = None
        for p in probes:
            if Path(p).is_absolute():
                if Path(p).exists():
                    found = p
                    break
            else:
                w = shutil.which(p)
                if w:
                    found = w
                    break
        if found:
            editors.append({"id": eid, "name": label, "path": found})
    return editors


def launch_workspace_components(
    raw_path: str,
    *,
    open_explorer: bool = False,
    open_powershell: bool = False,
    open_editor: bool = False,
    editor_id: str | None = None,
) -> dict[str, Any]:
    """Launch explicitly requested, allowlisted workspace components safely."""
    target = validate_directory_path(raw_path, must_exist=True)
    launched: list[str] = []
    errors: list[str] = []

    if open_explorer:
        try:
            open_in_explorer(str(target))
            launched.append("File Explorer")
        except (SecurityError, OSError) as exc:
            errors.append(f"Explorer: {exc}")

    if open_powershell:
        try:
            open_in_powershell(str(target))
            launched.append("PowerShell")
        except (SecurityError, OSError) as exc:
            errors.append(f"PowerShell: {exc}")

    if open_editor:
        editors = detect_editors()
        chosen = None
        if editor_id:
            chosen = next((e for e in editors if e["id"] == editor_id), None)
        if not chosen and editors:
            chosen = editors[0]
        if chosen and os.name == "nt":
            try:
                subprocess.Popen([chosen["path"], str(target)], shell=False)
                launched.append(chosen["name"])
            except OSError as exc:
                errors.append(f"{chosen['name']}: {exc}")
        else:
            errors.append("No supported editor detected.")

    return {"launched": launched, "errors": errors}
