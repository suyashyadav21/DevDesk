"""Project Intelligence Center (DevDesk v3.4.0).

Bounded, read-only inspection producing categorized readiness findings and
deterministic recommendations without inventing quality or security scores.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from typing import Any

from .code_explorer import LANGUAGE_BY_EXT, _is_excluded_entry, _is_reparse_or_symlink
from .config import BINARY_EXTENSIONS
from .deps_inspector import inspect_project_dependencies
from .discovery import detect_stack

_CACHE_LOCK = threading.RLock()
_INTEL_CACHE: dict[int, tuple[float, dict[str, Any]]] = {}
_CACHE_TTL_SEC = 120
MAX_INTEL_FILES = 500
MAX_INTEL_DEPTH = 4


def _count_source_metrics(root: Path) -> dict[str, Any]:
    file_count = 0
    approx_loc = 0
    test_files = 0
    docs_files: list[str] = []
    truncated = False
    lang_counts: dict[str, int] = {}

    stack: list[tuple[Path, int]] = [(root, 0)]
    while stack:
        if file_count >= MAX_INTEL_FILES:
            truncated = True
            break
        current, depth = stack.pop()
        if depth > MAX_INTEL_DEPTH:
            continue
        try:
            with os.scandir(str(current)) as it:
                for entry in it:
                    if file_count >= MAX_INTEL_FILES:
                        truncated = True
                        break
                    ep = Path(entry.path)
                    if _is_reparse_or_symlink(ep):
                        continue
                    try:
                        is_dir = entry.is_dir(follow_symlinks=False)
                    except OSError:
                        continue
                    ext = "" if is_dir else ep.suffix.lower()
                    if _is_excluded_entry(entry.name, is_dir, ext):
                        continue
                    if is_dir:
                        if depth + 1 <= MAX_INTEL_DEPTH:
                            stack.append((ep, depth + 1))
                        continue
                    if ext in BINARY_EXTENSIONS:
                        continue
                    file_count += 1
                    rel = ep.relative_to(root).as_posix()
                    lower_name = entry.name.lower()
                    if lower_name.endswith(".md"):
                        docs_files.append(rel)
                    if "test" in lower_name or rel.lower().startswith(("tests/", "test/")):
                        test_files += 1
                    lang = LANGUAGE_BY_EXT.get(ext)
                    if lang and lang not in ("text", "markdown", "json", "yaml", "toml", "ini"):
                        lang_counts[lang] = lang_counts.get(lang, 0) + 1
                    try:
                        if entry.stat(follow_symlinks=False).st_size <= 256 * 1024:
                            text = ep.read_bytes().decode("utf-8", errors="ignore")
                            approx_loc += text.count("\n") + (1 if text else 0)
                    except OSError:
                        pass
        except OSError:
            continue

    return {
        "file_count": file_count,
        "approx_loc": approx_loc,
        "test_files": test_files,
        "docs_count": len(docs_files),
        "docs_sample": sorted(docs_files)[:12],
        "lang_counts": [{"language": k, "files": v} for k, v in sorted(lang_counts.items(), key=lambda kv: kv[1], reverse=True)],
        "truncated": truncated,
    }


def build_project_intelligence(
    project: dict[str, Any],
    git_status: dict[str, Any],
    tasks: list[dict[str, Any]],
    milestones: list[dict[str, Any]],
    *,
    force: bool = False,
) -> dict[str, Any]:
    pid = int(project["id"])
    now = time.time()
    if not force:
        with _CACHE_LOCK:
            cached = _INTEL_CACHE.get(pid)
            if cached and (now - cached[0]) < _CACHE_TTL_SEC:
                return cached[1]

    root = Path(project["path"])
    exists = root.exists() and root.is_dir()
    languages, frameworks = detect_stack(root) if exists else (project.get("languages") or [], project.get("frameworks") or [])
    metrics = _count_source_metrics(root) if exists else {"file_count": 0, "approx_loc": 0, "test_files": 0, "docs_count": 0, "docs_sample": [], "lang_counts": [], "truncated": False}
    deps = inspect_project_dependencies(project) if exists else {"manifests": [], "lockfiles": []}

    top_names: set[str] = set()
    if exists:
        try:
            top_names = {p.name.lower() for p in root.iterdir()}
        except OSError:
            pass

    has_readme = any(n in top_names for n in ("readme.md", "readme.txt", "readme"))
    has_license = any(n in top_names for n in ("license", "license.md", "license.txt"))
    has_agents_md = "agents.md" in top_names
    has_test_dir = any(n in top_names for n in ("tests", "test", "__tests__", "spec"))
    has_manifests = bool(deps.get("manifests"))
    has_lockfile = bool(deps.get("lockfiles"))
    pending_tasks = sum(1 for t in tasks if t.get("status") == "pending")
    overdue_tasks = sum(1 for t in tasks if t.get("is_overdue"))

    recommendations: list[dict[str, str]] = []
    if not has_readme:
        recommendations.append({"category": "Documentation", "severity": "warning", "message": "README file missing at project root."})
    if not has_license:
        recommendations.append({"category": "Documentation", "severity": "info", "message": "LICENSE file missing at project root."})
    if not has_test_dir and metrics["test_files"] == 0:
        recommendations.append({"category": "Testing", "severity": "warning", "message": "No recognized test directory or test files detected."})
    if git_status.get("is_dirty"):
        recommendations.append({"category": "Repository", "severity": "warning", "message": "Uncommitted or untracked changes present in working tree."})
    if not (project.get("description") or "").strip():
        recommendations.append({"category": "Management", "severity": "info", "message": "Project description is not configured in DevDesk."})
    if overdue_tasks > 0:
        recommendations.append({"category": "Management", "severity": "warning", "message": f"{overdue_tasks} overdue task(s) need attention."})

    report = {
        "project_id": pid,
        "project_name": project["name"],
        "inspected_at": now,
        "exists": exists,
        "structure": {
            "languages": languages,
            "frameworks": frameworks,
            "file_count": metrics["file_count"],
            "approx_loc": metrics["approx_loc"],
            "lang_counts": metrics["lang_counts"],
            "truncated": metrics["truncated"],
        },
        "documentation": {
            "has_readme": has_readme,
            "has_license": has_license,
            "has_agents_md": has_agents_md,
            "docs_count": metrics["docs_count"],
            "docs_sample": metrics["docs_sample"],
        },
        "tooling": {
            "manifests": [m["file"] for m in deps.get("manifests", [])],
            "lockfiles": deps.get("lockfiles", []),
            "has_manifests": has_manifests,
            "has_lockfile": has_lockfile,
        },
        "testing": {
            "has_test_dir": has_test_dir,
            "test_files_found": metrics["test_files"],
            "note": "Presence of test files does not confirm tests pass.",
        },
        "repository": {
            "is_git": bool(git_status.get("is_git")),
            "branch": git_status.get("branch", ""),
            "upstream": git_status.get("upstream", ""),
            "ahead": int(git_status.get("ahead", 0)),
            "behind": int(git_status.get("behind", 0)),
            "is_dirty": bool(git_status.get("is_dirty")),
            "staged": int(git_status.get("staged_count", 0)),
            "unstaged": int(git_status.get("unstaged_count", 0)),
            "untracked": int(git_status.get("untracked_count", 0)),
            "remote_url": git_status.get("remote_url", ""),
        },
        "management": {
            "pending_tasks": pending_tasks,
            "overdue_tasks": overdue_tasks,
            "milestones": len(milestones),
            "last_opened_at": project.get("last_opened_at"),
        },
        "recommendations": recommendations,
        "limits": {"max_files": MAX_INTEL_FILES, "max_depth": MAX_INTEL_DEPTH},
    }
    with _CACHE_LOCK:
        _INTEL_CACHE[pid] = (now, report)
    return report
