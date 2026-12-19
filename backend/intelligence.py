"""Project Intelligence inspection & Portfolio Studio checklist/templates."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .discovery import detect_stack


def inspect_project_intelligence(project: dict[str, Any], git_status: dict[str, Any]) -> dict[str, Any]:
    """Inspect local project metadata transparently (never invents quality scores)."""
    path = Path(project["path"])
    exists = path.exists() and path.is_dir()

    languages, frameworks = detect_stack(path) if exists else (project.get("languages") or [], project.get("frameworks") or [])
    build_systems: list[str] = []
    package_managers: list[str] = []
    has_readme = False
    has_license = False
    has_tests = False
    has_agents_md = False
    has_screenshots = False
    readme_text = ""

    if exists:
        try:
            entries = {p.name.lower(): p for p in path.iterdir()}
        except OSError:
            entries = {}

        # Build systems
        for marker, label in (
            ("pyproject.toml", "pyproject.toml"),
            ("makefile", "Make"),
            ("cmakelists.txt", "CMake"),
            ("cargo.toml", "Cargo"),
            ("build.gradle", "Gradle"),
            ("build.gradle.kts", "Gradle"),
            ("pom.xml", "Maven"),
            ("vite.config.js", "Vite"),
            ("vite.config.ts", "Vite"),
            ("next.config.js", "Next.js"),
            ("next.config.mjs", "Next.js"),
            ("webpack.config.js", "Webpack"),
            ("pubspec.yaml", "Flutter/Pub"),
        ):
            if marker in entries and label not in build_systems:
                build_systems.append(label)

        # Package managers
        for marker, label in (
            ("pnpm-lock.yaml", "pnpm"),
            ("yarn.lock", "yarn"),
            ("package-lock.json", "npm"),
            ("bun.lockb", "bun"),
            ("poetry.lock", "Poetry"),
            ("uv.lock", "uv"),
            ("pipfile.lock", "Pipenv"),
            ("requirements.txt", "pip"),
            ("cargo.lock", "Cargo"),
            ("pubspec.lock", "Pub"),
            ("go.sum", "Go Modules"),
        ):
            if marker in entries and label not in package_managers:
                package_managers.append(label)

        # Docs / meta presence
        for cand in ("readme.md", "readme.txt", "readme"):
            if cand in entries and entries[cand].is_file():
                has_readme = True
                try:
                    readme_text = entries[cand].read_text(encoding="utf-8", errors="ignore").lower()[:16000]
                except OSError:
                    pass
                break

        has_license = any(k in entries for k in ("license", "license.md", "license.txt", "copying"))
        has_agents_md = "agents.md" in entries
        has_tests = any(k in entries and entries[k].is_dir() for k in ("tests", "test", "__tests__", "spec"))
        if not has_tests:
            has_tests = any(k.startswith("test_") and k.endswith(".py") for k in entries)
        has_screenshots = any(
            k in entries and entries[k].is_dir() for k in ("screenshots", "docs/screenshots")
        ) or any(k.endswith((".png", ".jpg", ".webp")) for k in entries)

    has_install_docs = any(tok in readme_text for tok in ("install", "setup", "getting started", "launch"))
    has_usage_docs = any(tok in readme_text for tok in ("usage", "how to use", "quick start", "run"))

    return {
        "exists": exists,
        "languages": languages,
        "frameworks": frameworks,
        "build_systems": build_systems,
        "package_managers": package_managers,
        "checks": {
            "readme": has_readme,
            "license": has_license,
            "tests_dir": has_tests,
            "agents_md": has_agents_md,
            "install_docs": has_install_docs,
            "usage_docs": has_usage_docs,
            "screenshots": has_screenshots,
            "description": bool((project.get("description") or "").strip()),
            "git_remote": bool(git_status.get("remote_url")),
            "recent_commits": bool(git_status.get("recent_commits")),
        },
        "git_summary": {
            "is_git": bool(git_status.get("is_git")),
            "branch": git_status.get("branch", ""),
            "uncommitted_count": int(git_status.get("staged_count", 0)) + int(git_status.get("unstaged_count", 0)) + int(git_status.get("untracked_count", 0)),
            "unpushed_count": int(git_status.get("ahead", 0)),
            "inactivity_days": git_status.get("inactivity_days"),
            "remote_url": git_status.get("remote_url", ""),
        },
        "note": "Presence of a test directory does not verify that tests pass.",
    }


def build_portfolio_templates(
    project: dict[str, Any],
    profile: dict[str, Any],
    intelligence: dict[str, Any],
) -> dict[str, str]:
    """Generate deterministic editable portfolio templates without inventing metrics."""
    name = project.get("name", "Project")
    objective = (profile.get("objective") or project.get("objective") or project.get("description") or "[Add project objective]").strip()
    tech = (profile.get("technologies") or ", ".join(intelligence.get("languages", []) + intelligence.get("frameworks", [])) or "[Add technologies]").strip()
    contribution = (profile.get("contribution") or "[Describe your personal contribution]").strip()
    challenges = (profile.get("challenges") or "[Describe technical challenges solved]").strip()
    results = (profile.get("results") or "[Add verified results only — no invented metrics]").strip()
    outcomes = (profile.get("outcomes") or "[Describe concrete outcomes]").strip()

    github_desc = f"{name}: {objective}"[:160]

    readme_outline = "\n".join(
        [
            f"# {name}",
            "",
            objective,
            "",
            "## Features",
            "- [List key implemented features]",
            "",
            f"## Tech Stack",
            f"- {tech}",
            "",
            "## Installation & Usage",
            "1. [Add prerequisite steps]",
            "2. [Add launch command]",
            "",
            "## Testing",
            "- [Add test command]",
            "",
            "## License",
            "- [Specify license]",
        ]
    )

    resume_bullets = "\n".join(
        [
            f"- Built {name} ({tech}): {objective}",
            f"- Contribution: {contribution}",
            f"- Solved: {challenges}",
            f"- Outcome: {results}",
        ]
    )

    linkedin = "\n".join(
        [
            f"I recently built {name} using {tech}.",
            "",
            f"Goal: {objective}",
            f"My contribution: {contribution}",
            f"Key challenge: {challenges}",
            f"Outcome: {outcomes}",
            "",
            "#SoftwareEngineering #DeveloperTools #OpenSource",
        ]
    )

    portfolio_desc = "\n".join(
        [
            f"### {name}",
            f"**Objective:** {objective}",
            f"**Stack:** {tech}",
            f"**Role / Contribution:** {contribution}",
            f"**Challenges Solved:** {challenges}",
            f"**Verified Results:** {results}",
            f"**Outcomes:** {outcomes}",
        ]
    )

    presentation = "\n".join(
        [
            f"# {name} — Presentation Summary",
            f"1. **Problem / Goal:** {objective}",
            f"2. **Architecture & Stack:** {tech}",
            f"3. **What I Built:** {contribution}",
            f"4. **Technical Challenges:** {challenges}",
            f"5. **Verified Outcomes:** {results} | {outcomes}",
        ]
    )

    return {
        "github_description": github_desc,
        "readme_outline": readme_outline,
        "resume_bullets": resume_bullets,
        "linkedin_post": linkedin,
        "portfolio_description": portfolio_desc,
        "presentation_summary": presentation,
    }
