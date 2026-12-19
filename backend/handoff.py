"""AI Agent Handoff Center — deterministic, local-only prompt builder.

Never calls external APIs, never includes arbitrary source file contents, and
excludes sensitive files (.env*, credentials, keys, tokens, build caches).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .context_gen import build_directory_tree, read_readme_excerpt
from .security import is_sensitive_filename

AGENT_PROFILES = {
    "antigravity": {
        "id": "antigravity",
        "name": "Google Antigravity",
        "instructions": "Work autonomously through prioritized milestones, run automated tests after changes, and keep explanations concise.",
    },
    "hermes": {
        "id": "hermes",
        "name": "Hermes Agent",
        "instructions": "Follow repository conventions strictly, verify each change with targeted checks, and report concrete outcomes clearly.",
    },
    "chatgpt": {
        "id": "chatgpt",
        "name": "ChatGPT",
        "instructions": "Provide structured, copy-ready guidance and code changes tailored to the exact stack and constraints listed below.",
    },
    "generic": {
        "id": "generic",
        "name": "Generic Coding Agent",
        "instructions": "Inspect the project structure carefully, preserve existing functionality, and avoid unnecessary dependencies.",
    },
}

HANDOFF_TYPES = {
    "continue": {"label": "Continue existing implementation", "goal": "Continue the current implementation from the documented next steps without breaking existing functionality."},
    "feature": {"label": "Implement a new feature", "goal": "Design and implement the requested feature cleanly following the existing project architecture."},
    "bug": {"label": "Fix a bug", "goal": "Diagnose the root cause, implement a minimal targeted fix, and add a regression test."},
    "review": {"label": "Review source code", "goal": "Review code structure, correctness, edge cases, and maintainability. Do not modify files unless requested."},
    "ui_review": {"label": "Review UI/UX", "goal": "Audit visual hierarchy, spacing, accessibility, contrast, responsiveness, and interaction states."},
    "security": {"label": "Security audit", "goal": "Identify potential security issues, input validation gaps, injection risks, and secret-handling risks."},
    "tests": {"label": "Write tests", "goal": "Add meaningful automated tests covering core behavior, edge cases, and failure handling."},
    "refactor": {"label": "Refactor", "goal": "Improve readability and modularity while strictly preserving observable behavior."},
    "release": {"label": "Prepare a release", "goal": "Verify documentation, changelog, versioning, tests, and release readiness."},
    "docs": {"label": "Generate documentation", "goal": "Update or create accurate, concise documentation matching the actual implementation."},
    "resume": {"label": "Resume interrupted work", "goal": "Quickly re-orient on the current repository state, unfinished tasks, and immediate next step."},
}

DEFAULT_HANDOFF_SECTIONS = {
    "overview": True,
    "objective": True,
    "architecture": True,
    "decisions": True,
    "stack": True,
    "git_branch": True,
    "recent_commits": True,
    "working_tree": True,
    "directory_tree": True,
    "current_milestone": True,
    "pending_tasks": True,
    "completed_tasks": False,
    "known_bugs": True,
    "constraints": True,
    "verification": True,
    "next_steps": True,
    "notes": True,
    "readme_excerpt": False,
}

COMPRESSION_BUDGETS = {
    "concise": 4000,
    "standard": 12000,
    "detailed": 28000,
}


def generate_handoff_prompt(
    *,
    project: dict[str, Any],
    git_status: dict[str, Any],
    tasks: list[dict[str, Any]],
    milestones: list[dict[str, Any]] | None = None,
    agent_profile: str = "antigravity",
    handoff_type: str = "continue",
    sections: dict[str, bool] | None = None,
    extra_instructions: str = "",
    output_requirements: str = "",
    extra_constraints: str = "",
    compression_mode: str = "standard",
    max_chars: int | None = None,
) -> dict[str, Any]:
    """Build a deterministic, prioritized Markdown handoff prompt."""
    profile = AGENT_PROFILES.get(agent_profile, AGENT_PROFILES["generic"])
    htype = HANDOFF_TYPES.get(handoff_type, HANDOFF_TYPES["continue"])
    mode = compression_mode if compression_mode in ("concise", "standard", "detailed", "custom") else "standard"

    if mode == "custom" and max_chars:
        budget = max(1000, min(int(max_chars), 64000))
    else:
        budget = max(1000, min(int(max_chars or COMPRESSION_BUDGETS.get(mode, 12000)), 64000))

    opts = dict(DEFAULT_HANDOFF_SECTIONS)
    if isinstance(sections, dict):
        for k in DEFAULT_HANDOFF_SECTIONS:
            if k in sections:
                opts[k] = bool(sections[k])

    project_path = Path(project["path"])
    # Each block carries a priority (1 = critical, always keep; 3 = trimmed first)
    blocks: list[tuple[int, str]] = []

    header = "\n".join(
        [
            f"# {htype['label']} — {project['name']}",
            f"**Target Agent:** {profile['name']}  ",
            f"**Handoff Type:** {htype['label']}  ",
            f"**Context Mode:** {mode.capitalize()} (budget: {budget:,} chars)",
            "",
            "> **Review before sharing:** Inspect this prompt carefully before sending it to any external AI service. Sensitive files (`.env*`, credentials, keys, tokens) and arbitrary source file contents are automatically excluded.",
        ]
    )
    blocks.append((1, header))

    goal_lines = ["## Mission", htype["goal"], "", f"- **Agent Guidance:** {profile['instructions']}"]
    if extra_instructions.strip():
        goal_lines.append(f"- **Additional Instructions:** {extra_instructions.strip()}")
    if output_requirements.strip():
        goal_lines.append(f"- **Output Requirements:** {output_requirements.strip()}")
    blocks.append((1, "\n".join(goal_lines)))

    # Critical constraints and next steps always have priority 1
    constraint_parts: list[str] = []
    if project.get("constraints"):
        constraint_parts.append(project["constraints"].strip())
    if extra_constraints.strip():
        constraint_parts.append(extra_constraints.strip())
    if opts["constraints"] and constraint_parts:
        blocks.append((1, "## Constraints\n" + "\n\n".join(constraint_parts)))

    if opts["next_steps"] and project.get("next_step"):
        blocks.append((1, f"## Immediate Next Step\n{project['next_step'].strip()}"))

    if opts["overview"]:
        ov = ["## Project Overview", f"- **Name:** {project['name']}", f"- **Path:** `{project['path']}`"]
        if project.get("status"):
            ov.append(f"- **Status:** {project['status']}")
        if project.get("priority"):
            ov.append(f"- **Priority:** {project['priority']}")
        if project.get("description"):
            ov.append(f"- **Description:** {project['description']}")
        if git_status.get("remote_url"):
            ov.append(f"- **Remote (redacted):** `{git_status['remote_url']}`")
        blocks.append((1, "\n".join(ov)))

    if opts["objective"] and project.get("objective"):
        blocks.append((1, f"## Project Objective\n{project['objective'].strip()}"))

    if opts["stack"]:
        langs = project.get("languages") or []
        fws = project.get("frameworks") or []
        blocks.append(
            (
                2,
                "## Technology Stack\n"
                f"- **Languages:** {', '.join(langs) if langs else 'Not detected'}\n"
                f"- **Frameworks / Tools:** {', '.join(fws) if fws else 'None detected'}",
            )
        )

    if opts["architecture"] and project.get("architecture_summary"):
        blocks.append((2, f"## Architecture Summary\n{project['architecture_summary'].strip()}"))

    if opts["decisions"] and project.get("decisions"):
        blocks.append((2, f"## Important Technical Decisions\n{project['decisions'].strip()}"))

    if opts["current_milestone"] and milestones:
        active_ms = [m for m in milestones if m.get("status") != "completed"]
        if active_ms:
            ms_lines = ["## Active Milestones"]
            for m in active_ms[:5]:
                pct = m.get("progress_pct", 0)
                target = f" (target: {m['target_date']})" if m.get("target_date") else ""
                ms_lines.append(f"- **{m['title']}**{target} — {pct}% complete ({m.get('completed_tasks', 0)}/{m.get('total_tasks', 0)} tasks)")
            blocks.append((2, "\n".join(ms_lines)))

    if opts["pending_tasks"]:
        pending = [t for t in tasks if t.get("status") == "pending"]
        if pending:
            lines = ["## Pending Tasks"]
            limit = 8 if mode == "concise" else 20
            for t in pending[:limit]:
                due = f" (due {t['due_date']})" if t.get("due_date") else ""
                lines.append(f"- [ ] **[{str(t.get('priority', 'medium')).upper()}]** {t['title']}{due}")
            blocks.append((1, "\n".join(lines)))

    if opts["known_bugs"] and project.get("known_bugs"):
        blocks.append((2, f"## Known Bugs & Issues\n{project['known_bugs'].strip()}"))

    if opts["verification"] and project.get("verification_results"):
        blocks.append((2, f"## Latest Verification Results\n{project['verification_results'].strip()}"))

    if opts["git_branch"] and git_status.get("is_git"):
        gl = ["## Git State", f"- **Branch:** `{git_status.get('branch') or 'unknown'}`"]
        if git_status.get("upstream"):
            gl.append(
                f"- **Upstream:** `{git_status['upstream']}` "
                f"(+{git_status.get('ahead', 0)} ahead / -{git_status.get('behind', 0)} behind, local ref)"
            )
        blocks.append((2, "\n".join(gl)))

    if opts["working_tree"] and git_status.get("is_git"):
        if git_status.get("is_dirty"):
            wt = [
                "## Working Tree Changes",
                f"- Staged: {git_status.get('staged_count', 0)} | Unstaged: {git_status.get('unstaged_count', 0)} | Untracked: {git_status.get('untracked_count', 0)}",
            ]
            for item in (git_status.get("uncommitted_files") or [])[: (10 if mode == "concise" else 25)]:
                fname = item.get("file", "")
                if not is_sensitive_filename(os.path.basename(fname)):
                    wt.append(f"  - `{item.get('status', 'M')}` `{fname}`")
            for ufile in (git_status.get("untracked_files") or [])[: (6 if mode == "concise" else 15)]:
                if not is_sensitive_filename(os.path.basename(ufile)):
                    wt.append(f"  - `??` `{ufile}`")
            blocks.append((2, "\n".join(wt)))
        else:
            blocks.append((3, "## Working Tree Changes\n- Clean working tree."))

    if opts["recent_commits"] and git_status.get("recent_commits"):
        limit = 5 if mode == "concise" else (12 if mode == "detailed" else 8)
        cl = ["## Recent Commits"]
        for c in git_status["recent_commits"][:limit]:
            cl.append(f"- `{c.get('short_hash')}` ({(c.get('date') or '')[:10]}) {c.get('subject')}")
        blocks.append((3, "\n".join(cl)))

    if opts["completed_tasks"]:
        done = [t for t in tasks if t.get("status") == "completed"]
        if done:
            blocks.append(
                (3, "## Recently Completed Tasks\n" + "\n".join(f"- [x] {t['title']}" for t in done[:10]))
            )

    if opts["notes"] and project.get("notes"):
        note_limit = 600 if mode == "concise" else (2400 if mode == "detailed" else 1200)
        note_txt = project["notes"].strip()
        if len(note_txt) > note_limit:
            note_txt = note_txt[:note_limit].rstrip() + "\n...(notes trimmed for context budget)"
        blocks.append((3, f"## Project Notes\n{note_txt}"))

    if opts["directory_tree"] and project_path.exists():
        max_depth = 2 if mode == "concise" else (4 if mode == "detailed" else 3)
        max_entries = 50 if mode == "concise" else (160 if mode == "detailed" else 100)
        tree_lines = build_directory_tree(project_path, max_depth=max_depth, max_entries=max_entries)
        if tree_lines:
            blocks.append(
                (
                    3,
                    "## Directory Structure (Filtered)\n```text\n"
                    + f"{project['name']}/\n"
                    + "\n".join(tree_lines)
                    + "\n```",
                )
            )

    if opts["readme_excerpt"] and project_path.exists():
        excerpt = read_readme_excerpt(project_path, max_chars=800 if mode == "concise" else 1800)
        if excerpt:
            blocks.append((3, f"## README Excerpt\n{excerpt}"))

    # Deterministic priority-aware assembly: include priority 1, then 2, then 3 within budget
    selected: list[str] = []
    used = 0
    truncated = False
    omitted_sections = 0

    for priority_level in (1, 2, 3):
        for prio, text in blocks:
            if prio != priority_level:
                continue
            needed = len(text) + (2 if selected else 0)
            if used + needed <= budget or priority_level == 1 and not selected:
                selected.append(text)
                used += needed
            elif priority_level == 1:
                # Hard cap only if even priority-1 blocks exceed budget
                remaining = budget - used - 48
                if remaining > 120:
                    selected.append(text[:remaining].rstrip() + "\n...(trimmed to context budget)")
                    used = budget
                truncated = True
                omitted_sections += 1
            else:
                truncated = True
                omitted_sections += 1

    markdown = "\n\n".join(selected).strip()
    if len(markdown) > budget:
        markdown = markdown[:budget].rstrip() + "\n\n...(truncated at budget limit)"
        truncated = True

    char_count = len(markdown)
    return {
        "markdown": markdown,
        "char_count": char_count,
        "approx_tokens": max(1, round(char_count / 4)) if char_count else 0,
        "budget_chars": budget,
        "compression_mode": mode,
        "truncated": truncated,
        "omitted_sections": omitted_sections,
        "agent_profile": profile["id"],
        "agent_name": profile["name"],
        "handoff_type": handoff_type,
        "warning": "Review generated context carefully before sharing it with an external AI service.",
    }
