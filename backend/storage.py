"""Read-only Developer Storage Analyzer.

Scans only explicitly selected/registered project directories, never follows
symlinks/junctions/reparse points, avoids double-counting nested artifacts,
and never deletes any files.
"""

from __future__ import annotations

import os
import stat
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .config import ARTIFACT_DIR_CATEGORIES

FILE_ATTRIBUTE_REPARSE_POINT = 0x0400


def _is_reparse_or_link(entry_path: str) -> bool:
    """Safely detect symlinks, Windows junctions, and reparse points."""
    try:
        if os.path.islink(entry_path):
            return True
        st = os.lstat(entry_path)
        if stat.S_ISLNK(st.st_mode):
            return True
        attrs = getattr(st, "st_file_attributes", 0)
        if attrs & FILE_ATTRIBUTE_REPARSE_POINT:
            return True
    except OSError:
        return True
    return False


def _dir_size_safe(root_path: str, cancel_event: threading.Event | None = None) -> tuple[int, float]:
    """Compute directory size in bytes without following links/junctions."""
    total = 0
    latest_mtime = 0.0
    stack = [root_path]

    while stack:
        if cancel_event and cancel_event.is_set():
            break
        current = stack.pop()
        try:
            with os.scandir(current) as it:
                for entry in it:
                    if cancel_event and cancel_event.is_set():
                        break
                    if _is_reparse_or_link(entry.path):
                        continue
                    try:
                        st = entry.stat(follow_symlinks=False)
                        if st.st_mtime > latest_mtime:
                            latest_mtime = st.st_mtime
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        elif entry.is_file(follow_symlinks=False):
                            total += st.st_size
                    except OSError:
                        continue
        except OSError:
            continue
    return total, latest_mtime


def scan_projects_storage(
    projects: list[dict[str, Any]],
    *,
    progress_cb: Callable[[float, str], None] | None = None,
    cancel_event: threading.Event | None = None,
    max_depth: int = 4,
) -> list[dict[str, Any]]:
    """Scan registered project directories for known development artifact folders."""
    results: list[dict[str, Any]] = []
    total_projects = max(1, len(projects))
    now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    for idx, proj in enumerate(projects):
        if cancel_event and cancel_event.is_set():
            break
        proj_path = proj.get("path", "")
        if progress_cb:
            progress_cb(idx / total_projects, f"Scanning {proj.get('name', proj_path)}…")
        if not proj_path or not os.path.isdir(proj_path) or _is_reparse_or_link(proj_path):
            continue

        # Breadth-first walk that stops descending into matched artifact dirs (avoids double-counting)
        stack: list[tuple[str, int]] = [(proj_path, 0)]
        while stack:
            if cancel_event and cancel_event.is_set():
                break
            current, depth = stack.pop()
            if depth > max_depth:
                continue
            try:
                with os.scandir(current) as it:
                    for entry in it:
                        if cancel_event and cancel_event.is_set():
                            break
                        if _is_reparse_or_link(entry.path):
                            continue
                        try:
                            if not entry.is_dir(follow_symlinks=False):
                                continue
                        except OSError:
                            continue

                        name_lower = entry.name.lower()
                        if name_lower == ".git":
                            continue

                        if name_lower in ARTIFACT_DIR_CATEGORIES:
                            size_bytes, mtime = _dir_size_safe(entry.path, cancel_event)
                            modified_iso = (
                                datetime.fromtimestamp(mtime, tz=timezone.utc).replace(microsecond=0).isoformat()
                                if mtime > 0
                                else None
                            )
                            results.append(
                                {
                                    "project_id": proj.get("id"),
                                    "project_name": proj.get("name", ""),
                                    "artifact_path": os.path.normpath(entry.path),
                                    "artifact_name": entry.name,
                                    "category": ARTIFACT_DIR_CATEGORIES[name_lower],
                                    "size_bytes": size_bytes,
                                    "modified_at": modified_iso,
                                    "scanned_at": now_iso,
                                }
                            )
                            # Do NOT descend into matched artifact folder (prevents double-counting)
                            continue

                        if depth + 1 <= max_depth:
                            stack.append((entry.path, depth + 1))
            except OSError:
                continue

    if progress_cb:
        progress_cb(1.0, f"Found {len(results)} artifact director{'y' if len(results) == 1 else 'ies'}")
    results.sort(key=lambda r: r["size_bytes"], reverse=True)
    return results
