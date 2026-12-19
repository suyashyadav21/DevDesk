"""Project discovery and language/framework detection."""

from __future__ import annotations

import json
from pathlib import Path

from .security import validate_directory_path


def detect_stack(project_dir: Path) -> tuple[list[str], list[str]]:
    """Detect languages and frameworks using common top-level indicator files."""
    languages: list[str] = []
    frameworks: list[str] = []

    if not project_dir.exists() or not project_dir.is_dir():
        return languages, frameworks

    try:
        entries = {p.name.lower(): p for p in project_dir.iterdir()}
    except OSError:
        return languages, frameworks

    def add_lang(name: str) -> None:
        if name not in languages:
            languages.append(name)

    def add_fw(name: str) -> None:
        if name not in frameworks:
            frameworks.append(name)

    # Python
    if any(k in entries for k in ("pyproject.toml", "requirements.txt", "setup.py", "pipfile")):
        add_lang("Python")
        py_files_text = ""
        for fname in ("pyproject.toml", "requirements.txt"):
            if fname in entries:
                try:
                    py_files_text += entries[fname].read_text(encoding="utf-8", errors="ignore").lower()[:16000]
                except OSError:
                    pass
        for dep, label in (
            ("django", "Django"),
            ("fastapi", "FastAPI"),
            ("flask", "Flask"),
            ("streamlit", "Streamlit"),
            ("pytest", "pytest"),
            ("pytorch", "PyTorch"),
            ("torch", "PyTorch"),
            ("tensorflow", "TensorFlow"),
        ):
            if dep in py_files_text:
                add_fw(label)

    # JavaScript / TypeScript / Node
    if "package.json" in entries:
        add_lang("TypeScript" if "tsconfig.json" in entries else "JavaScript")
        try:
            pkg = json.loads(entries["package.json"].read_text(encoding="utf-8", errors="ignore")[:32000])
            deps = {}
            deps.update(pkg.get("dependencies", {}) if isinstance(pkg.get("dependencies"), dict) else {})
            deps.update(pkg.get("devDependencies", {}) if isinstance(pkg.get("devDependencies"), dict) else {})
            dep_keys = {k.lower() for k in deps.keys()}
            if "typescript" in dep_keys:
                add_lang("TypeScript")
            for dep, label in (
                ("next", "Next.js"),
                ("react", "React"),
                ("vue", "Vue"),
                ("svelte", "Svelte"),
                ("express", "Express"),
                ("vite", "Vite"),
                ("tailwindcss", "Tailwind"),
                ("electron", "Electron"),
                ("astro", "Astro"),
            ):
                if dep in dep_keys:
                    add_fw(label)
        except (OSError, json.JSONDecodeError):
            pass
    elif "tsconfig.json" in entries:
        add_lang("TypeScript")

    # Rust
    if "cargo.toml" in entries:
        add_lang("Rust")
        try:
            cargo_txt = entries["cargo.toml"].read_text(encoding="utf-8", errors="ignore").lower()[:16000]
            for dep, label in (("tauri", "Tauri"), ("axum", "Axum"), ("actix-web", "Actix"), ("tokio", "Tokio")):
                if dep in cargo_txt:
                    add_fw(label)
        except OSError:
            pass

    # Dart / Flutter
    if "pubspec.yaml" in entries:
        add_lang("Dart")
        try:
            pub_txt = entries["pubspec.yaml"].read_text(encoding="utf-8", errors="ignore").lower()[:16000]
            if "flutter:" in pub_txt or "flutter_test" in pub_txt:
                add_fw("Flutter")
        except OSError:
            pass

    # Go
    if "go.mod" in entries:
        add_lang("Go")

    # Java / Kotlin
    if any(k in entries for k in ("pom.xml", "build.gradle", "build.gradle.kts")):
        add_lang("Kotlin" if "build.gradle.kts" in entries else "Java")
        if "build.gradle" in entries or "build.gradle.kts" in entries:
            add_fw("Gradle")
        if "pom.xml" in entries:
            add_fw("Maven")

    # C# / .NET
    if any(k.endswith((".csproj", ".sln")) for k in entries):
        add_lang("C#")
        add_fw(".NET")

    # C / C++
    if "cmakelists.txt" in entries or any(k.endswith(".cpp") for k in entries):
        add_lang("C++")

    # Fallback & supplemental bounded scan of top-level + 1-level source directories
    # Ensures projects without root manifests (e.g. stdlib Python + vanilla JS/CSS apps like DevDesk)
    # still get accurate language badges without scanning large dependency folders.
    skip_dirs = {
        ".git", "node_modules", ".venv", "venv", "__pycache__", "build", "dist",
        "target", ".next", ".dart_tool", ".gradle", ".idea", ".vscode", "data",
    }
    ext_map = {
        ".py": "Python",
        ".js": "JavaScript",
        ".mjs": "JavaScript",
        ".jsx": "JavaScript",
        ".ts": "TypeScript",
        ".tsx": "TypeScript",
        ".rs": "Rust",
        ".go": "Go",
        ".dart": "Dart",
        ".java": "Java",
        ".kt": "Kotlin",
        ".cs": "C#",
        ".cpp": "C++",
        ".c": "C",
        ".html": "HTML/CSS",
        ".css": "HTML/CSS",
        ".bat": "Batch",
        ".ps1": "PowerShell",
    }
    counts: dict[str, int] = {}
    scanned = 0
    max_scan = 180
    dirs_to_check = [project_dir]
    for p in entries.values():
        if p.is_dir() and p.name.lower() not in skip_dirs:
            dirs_to_check.append(p)

    for d in dirs_to_check:
        if scanned >= max_scan:
            break
        try:
            for item in d.iterdir():
                if scanned >= max_scan:
                    break
                if item.is_file():
                    scanned += 1
                    lang = ext_map.get(item.suffix.lower())
                    if lang:
                        counts[lang] = counts.get(lang, 0) + 1
                elif item.is_dir() and d != project_dir and item.name.lower() not in skip_dirs:
                    # Check 2nd-level (e.g. frontend/js, frontend/styles)
                    try:
                        for sub in item.iterdir():
                            if scanned >= max_scan:
                                break
                            if sub.is_file():
                                scanned += 1
                                lang = ext_map.get(sub.suffix.lower())
                                if lang:
                                    counts[lang] = counts.get(lang, 0) + 1
                    except OSError:
                        pass
        except OSError:
            continue

    # Rank detected languages by file count (excluding Batch/PowerShell unless dominant)
    primary_candidates = sorted(
        [(k, v) for k, v in counts.items() if k not in ("Batch", "PowerShell")],
        key=lambda kv: kv[1],
        reverse=True,
    )
    for lang, _ in primary_candidates:
        add_lang(lang)
    if not languages:
        for lang, _ in sorted(counts.items(), key=lambda kv: kv[1], reverse=True):
            add_lang(lang)

    return languages[:5], frameworks[:5]


def discover_git_repositories(discovery_dir: str) -> list[dict[str, object]]:
    """Discover Git repositories among immediate child directories only."""
    root = validate_directory_path(discovery_dir, must_exist=True)
    discovered: list[dict[str, object]] = []
    try:
        children = sorted(root.iterdir(), key=lambda p: p.name.lower())
    except OSError:
        return discovered

    for child in children:
        try:
            if not child.is_dir():
                continue
            # Check for .git directory or file (worktree/submodule)
            git_marker = child / ".git"
            if not git_marker.exists():
                continue
            languages, frameworks = detect_stack(child)
            discovered.append(
                {
                    "name": child.name,
                    "path": str(child.resolve()),
                    "languages": languages,
                    "frameworks": frameworks,
                }
            )
        except OSError:
            continue
    return discovered
