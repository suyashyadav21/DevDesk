"""Static Dependency Manifest Inspector (never executes code or installs packages).

Supports requirements*.txt, pyproject.toml (stdlib tomllib), package.json,
Cargo.toml, pubspec.yaml, and build.gradle(.kts) presence.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import Any


def _parse_requirements(path: Path) -> list[dict[str, str]]:
    deps: list[dict[str, str]] = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")[:64000]
    except OSError:
        return deps
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        m = re.match(r"^([A-Za-z0-9._-]+(?:\[[^\]]+\])?)\s*(.*)$", line)
        if m:
            deps.append({"name": m.group(1), "constraint": m.group(2).strip() or "*", "dev": False})
    return deps[:200]


def _parse_pyproject(path: Path) -> list[dict[str, str]]:
    deps: list[dict[str, str]] = []
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8", errors="replace")[:64000])
    except Exception:
        return deps
    proj = data.get("project", {}) if isinstance(data.get("project"), dict) else {}
    for raw in proj.get("dependencies", []) or []:
        if isinstance(raw, str):
            m = re.match(r"^([A-Za-z0-9._-]+(?:\[[^\]]+\])?)\s*(.*)$", raw.strip())
            if m:
                deps.append({"name": m.group(1), "constraint": m.group(2).strip() or "*", "dev": False})
    opt = proj.get("optional-dependencies", {}) if isinstance(proj.get("optional-dependencies"), dict) else {}
    for grp, items in opt.items():
        if not isinstance(items, list):
            continue
        for raw in items:
            if isinstance(raw, str):
                m = re.match(r"^([A-Za-z0-9._-]+(?:\[[^\]]+\])?)\s*(.*)$", raw.strip())
                if m:
                    deps.append({"name": m.group(1), "constraint": m.group(2).strip() or "*", "dev": grp.lower() in ("dev", "test", "lint")})
    return deps[:200]


def _parse_package_json(path: Path) -> list[dict[str, str]]:
    deps: list[dict[str, str]] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace")[:64000])
    except Exception:
        return deps
    for k, v in (data.get("dependencies") or {}).items():
        deps.append({"name": str(k), "constraint": str(v), "dev": False})
    for k, v in (data.get("devDependencies") or {}).items():
        deps.append({"name": str(k), "constraint": str(v), "dev": True})
    return deps[:250]


def _parse_cargo_toml(path: Path) -> list[dict[str, str]]:
    deps: list[dict[str, str]] = []
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8", errors="replace")[:64000])
    except Exception:
        return deps
    for section, is_dev in (("dependencies", False), ("dev-dependencies", True)):
        tbl = data.get(section)
        if not isinstance(tbl, dict):
            continue
        for k, v in tbl.items():
            ver = v if isinstance(v, str) else (v.get("version", "*") if isinstance(v, dict) else "*")
            deps.append({"name": str(k), "constraint": str(ver), "dev": is_dev})
    return deps[:200]


def _parse_pubspec(path: Path) -> list[dict[str, str]]:
    deps: list[dict[str, str]] = []
    try:
        lines = path.read_text(encoding="utf-8", errors="replace")[:64000].splitlines()
    except OSError:
        return deps
    mode: str | None = None
    for line in lines:
        if not line.strip() or line.strip().startswith("#"):
            continue
        if not line.startswith(" "):
            if line.startswith("dependencies:"):
                mode = "prod"
            elif line.startswith("dev_dependencies:"):
                mode = "dev"
            else:
                mode = None
            continue
        if mode and line.startswith("  ") and not line.startswith("    "):
            parts = line.strip().split(":", 1)
            if len(parts) == 2 and parts[0].strip():
                deps.append({"name": parts[0].strip(), "constraint": parts[1].strip() or "*", "dev": mode == "dev"})
    return deps[:200]


def inspect_project_dependencies(project: dict[str, Any]) -> dict[str, Any]:
    root = Path(project["path"])
    manifests: list[dict[str, Any]] = []
    if not root.exists() or not root.is_dir():
        return {"project_id": project["id"], "project_name": project["name"], "exists": False, "manifests": [], "note": "Project directory missing."}

    lockfiles = [
        name for name in ("package-lock.json", "pnpm-lock.yaml", "yarn.lock", "poetry.lock", "uv.lock", "Cargo.lock", "pubspec.lock", "go.sum")
        if (root / name).exists()
    ]

    checks = [
        ("pyproject.toml", "Python", _parse_pyproject),
        ("requirements.txt", "Python", _parse_requirements),
        ("package.json", "JavaScript/Node", _parse_package_json),
        ("Cargo.toml", "Rust", _parse_cargo_toml),
        ("pubspec.yaml", "Dart/Flutter", _parse_pubspec),
    ]
    for fname, eco, parser in checks:
        fp = root / fname
        if fp.exists() and fp.is_file():
            deps = parser(fp)
            manifests.append(
                {
                    "file": fname,
                    "ecosystem": eco,
                    "total_count": len(deps),
                    "dev_count": sum(1 for d in deps if d.get("dev")),
                    "dependencies": deps,
                }
            )

    for gradle_name in ("build.gradle", "build.gradle.kts"):
        fp = root / gradle_name
        if fp.exists() and fp.is_file():
            manifests.append({"file": gradle_name, "ecosystem": "Java/Kotlin (Gradle)", "total_count": 0, "dev_count": 0, "dependencies": []})

    return {
        "project_id": project["id"],
        "project_name": project["name"],
        "exists": True,
        "lockfiles": lockfiles,
        "manifests": manifests,
        "note": "Declared dependencies parsed statically from manifest files. Does not verify installed versions or vulnerabilities.",
    }
