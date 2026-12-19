"""Safe local quick actions (File Explorer and PowerShell in validated project dir)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from .security import validate_directory_path


def open_in_explorer(raw_path: str) -> None:
    target = validate_directory_path(raw_path, must_exist=True)
    if os.name == "nt":
        subprocess.Popen(["explorer.exe", str(target)], shell=False)
    else:
        raise OSError("File Explorer action is only supported on Windows.")


def open_in_powershell(raw_path: str) -> None:
    target = validate_directory_path(raw_path, must_exist=True)
    if os.name == "nt":
        # Safe argument array with -NoProfile so untrusted profile scripts are not executed.
        subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-NoExit", "-WorkingDirectory", str(target)],
            cwd=str(target),
            shell=False,
            creationflags=subprocess.CREATE_NEW_CONSOLE,
        )
    else:
        raise OSError("PowerShell action is only supported on Windows.")


def path_exists(raw_path: str) -> bool:
    try:
        return Path(raw_path).is_dir()
    except OSError:
        return False
