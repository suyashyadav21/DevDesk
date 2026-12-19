"""Structured AI Context Markdown generator with strict sensitive-file exclusions."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .config import BINARY_EXTENSIONS
from .security import is_excluded_dirname, is_sensitive_filename

DEFAULT_SECTIONS = {
    "overview": True,
    "stack": True,
    "git_branch": True,
    "recent_commits": True,
    "working_tree": True,
    "directory_tree": True,
    "notes": True,
    "pending_tasks": True,
    "next_steps": True,
    "readme_excerpt": False,
}


def build_directory_tree(
    project_path: Path,
    *,
    max_depth: int = 3,
    max_entries: int = 120,
) -> list[str]:
    """Generate a safe directory listing excluding sensitive files, caches, and build artifacts."""
    lines: list[str] = []
    if not project_path.exists() or not project_path.is_dir():
        return lines

    count = 0

    def walk(current: Path, depth: int, prefix: str) -> None:
        nonlocal count
        if depth > max_depth or count >= max_entries:
            return
        try:
            entries = sorted(
                current.iterdir(),
                key=lambda p: (not p.is_dir(), p.name.lower()),
            )
        except OSError:
            return

        filtered: list[Path] = []
        for entry in entries:
            name = entry.name
            if entry.is_dir():
                if is_excluded_dirname(name):
                    continue
                filtered.append(entry)
            else:
                if is_sensitive_filename(name):
                    continue
                if entry.suffix.lower() in BINARY_EXTENSIONS:
                    continue
                filtered.append(entry)

        for idx, entry in enumerate(filtered):
            if count >= max_entries:
                lines.append(f"{prefix}... (truncated)")
                return
            is_last = idx == len(filtered) - 1
            connector = "└── " if is_last else "├── "
            display_name = f"{entry.name}/" if entry.is_dir() else entry.name
            lines.append(f"{prefix}{connector}{display_name}")
            count += 1
            if entry.is_dir():
                child_prefix = prefix + ("    " if is_last else "│   ")
                walk(entry, depth + 1, child_prefix)

    walk(project_path, 1, "")
    return lines


def read_readme_excerpt(project_path: Path, max_chars: int = 1800) -> str:
    """Safely read an excerpt of README.md if present (never arbitrary source files)."""
    for candidate_name in ("README.md", "readme.md", "README.txt"):
        candidate = project_path / candidate_name
        try:
            if candidate.exists() and candidate.is_file():
                # Ensure it's inside project_path and not a symlink pointing elsewhere
                resolved = candidate.resolve(strict=True)
                resolved.relative_to(project_path.resolve(strict=True))
                text = resolved.read_text(encoding="utf-8", errors="replace").strip()
                if len(text) > max_chars:
                    return text[:max_chars].rstrip() + "\n\n...(excerpt truncated)"
                return text
        except (OSError, ValueError):
            continue
    return ""


def generate_ai_context(
    *,
    project: dict[str, Any],
    git_status: dict[str, Any],
    tasks: list[dict[str, Any]],
    sections: dict[str, bool] | None = None,
    max_chars: int = 12000,
) -> dict[str, Any]:
    """Generate structured Markdown context suitable for external AI assistants."""
    opts = dict(DEFAULT_SECTIONS)
    if isinstance(sections, dict):
        for key in DEFAULT_SECTIONS:
            if key in sections:
                opts[key] = bool(sections[key])

    max_chars = max(1000, min(int(max_chars or 12000), 64000))
    project_path = Path(project["path"])
    parts: list[str] = []

    parts.append(f"# Project Context: {project['name']}")
    parts.append(
        "> Review this generated context before sharing it with any external AI service."
    )

    if opts["overview"]:
        lines = ["## Overview", f"- **Name:** {project['name']}", f"- **Path:** `{project['path']}`"]
        if project.get("description"):
            lines.append(f"- **Description:** {project['description']}")
        if git_status.get("remote_url"):
            lines.append(f"- **Remote (redacted):** `{git_status['remote_url']}`")
        parts.append("\n".join(lines))

    if opts["stack"]:
        langs = project.get("languages") or []
        fws = project.get("frameworks") or []
        lines = ["## Technology Stack"]
        lines.append(f"- **Languages:** {', '.join(langs) if langs else 'Not detected'}")
        lines.append(f"- **Frameworks / Tools:** {', '.join(fws) if fws else 'None detected'}")
        parts.append("\n".join(lines))

    if opts["git_branch"] and git_status.get("is_git"):
        lines = [
            "## Git Branch & Tracking",
            f"- **Branch:** `{git_status.get('branch') or 'unknown'}`",
        ]
        if git_status.get("upstream"):
            lines.append(
                f"- **Upstream:** `{git_status['upstream']}` "
                f"(+{git_status.get('ahead', 0)} ahead / -{git_status.get('behind', 0)} behind, "
                "based on locally known upstream refs)"
            )
        else:
            lines.append("- **Upstream:** None configured")
        parts.append("\n".join(lines))

    if opts["working_tree"] and git_status.get("is_git"):
        lines = ["## Working Tree Summary"]
        if git_status.get("is_dirty"):
            lines.append(
                f"- Staged: {git_status.get('staged_count', 0)} | "
                f"Unstaged: {git_status.get('unstaged_count', 0)} | "
                f"Untracked: {git_status.get('untracked_count', 0)}"
            )
            for item in git_status.get("uncommitted_files", [])[:25]:
                fname = item.get("file", "")
                if is_sensitive_filename(os.path.basename(fname)):
                    continue
                lines.append(f"  - `{item.get('status', 'M')}` `{fname}`")
            for ufile in git_status.get("untracked_files", [])[:15]:
                if is_sensitive_filename(os.path.basename(ufile)):
                    continue
                lines.append(f"  - `??` `{ufile}`")
        else:
            lines.append("- Working tree is clean.")
        parts.append("\n".join(lines))

    if opts["recent_commits"] and git_status.get("recent_commits"):
        lines = ["## Recent Commits"]
        for c in git_status["recent_commits"][:10]:
            date_short = (c.get("date") or "")[:10]
            lines.append(f"- `{c.get('short_hash')}` ({date_short}) {c.get('subject')} — {c.get('author')}")
        parts.append("\n".join(lines))

    if opts["directory_tree"] and project_path.exists():
        tree_lines = build_directory_tree(project_path)
        if tree_lines:
            lines = [
                "## Directory Structure (Filtered)",
                "_Excludes `.env*`, credentials, keys, `.git`, `node_modules`, `.venv`, `build`, `dist`, and binaries._",
                "```text",
                f"{project['name']}/",
                *tree_lines,
                "```",
            ]
            parts.append("\n".join(lines))

    if opts["next_steps"] and project.get("next_step"):
        parts.append(f"## Next Step\n{project['next_step'].strip()}")

    if opts["pending_tasks"]:
        pending = [t for t in tasks if t.get("status") == "pending"]
        if pending:
            lines = ["## Pending Tasks"]
            for t in pending:
                prio = (t.get("priority") or "medium").upper()
                line = f"- [ ] **[{prio}]** {t['title']}"
                if t.get("description"):
                    line += f" — {t['description']}"
                lines.append(line)
            parts.append("\n".join(lines))

    if opts["notes"] and project.get("notes"):
        parts.append(f"## Project Notes\n{project['notes'].strip()}")

    if opts["readme_excerpt"] and project_path.exists():
        excerpt = read_readme_excerpt(project_path)
        if excerpt:
            parts.append(f"## README Excerpt\n{excerpt}")

    markdown = "\n\n".join(parts).strip()
    truncated = False
    if len(markdown) > max_chars:
        markdown = markdown[:max_chars].rstrip() + "\n\n...(context truncated at size limit)"
        truncated = True

    char_count = len(markdown)
    approx_tokens = max(1, round(char_count / 4)) if char_count else 0

    return {
        "markdown": markdown,
        "char_count": char_count,
        "approx_tokens": approx_tokens,
        "max_chars": max_chars,
        "truncated": truncated,
        "warning": "Review generated context carefully before sharing it with an external AI service.",
    }
