"""Configuration constants and defaults for DevDesk v2.0."""

from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "DevDesk"
APP_VERSION = "3.6.0"
SCHEMA_VERSION = 5
HOST = "127.0.0.1"
DEFAULT_PORT = 4173
MAX_PORT_ATTEMPTS = 20

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
ASSETS_DIR = BASE_DIR / "assets"
DEFAULT_DATA_DIR = BASE_DIR / "data"
DEFAULT_DB_PATH = Path(os.environ.get("DEVDESK_DB_PATH", str(DEFAULT_DATA_DIR / "devdesk.db")))
DEFAULT_BACKUP_DIR = DEFAULT_DATA_DIR / "backups"

DEFAULT_DASHBOARD_WIDGET_ORDER = [
    "commit_heatmap",
    "pinned",
    "recent_projects",
    "attention",
    "git_activity",
    "pending_tasks",
    "recent_handoffs",
    "storage_summary",
    "system_health",
]

DEFAULT_DASHBOARD_WIDGETS = {
    "resume": True,
    "commit_heatmap": True,
    "pinned": True,
    "recent_projects": True,
    "attention": True,
    "git_activity": True,
    "pending_tasks": True,
    "recent_handoffs": True,
    "focus_summary": True,
    "system_health": True,
    "storage_summary": True,
    "ai_handoff": True,
}

DEFAULT_SETTINGS = {
    "display_name": "Suyash",
    "discovery_dir": r"C:\Projects",
    "theme": "dark",
    "accent": "indigo",
    "custom_accent": "#818CF8",
    "density": "comfortable",
    "refresh_interval_sec": 60,
    "sysmon_interval_sec": 3,
    "sidebar_collapsed": False,
    "focus_duration_min": 25,
    "break_duration_min": 5,
    "focus_sound": True,
    "backup_retention_count": 10,
    "startup_mode": "restore",
    "dashboard_widgets": DEFAULT_DASHBOARD_WIDGETS,
    "dashboard_widget_order": DEFAULT_DASHBOARD_WIDGET_ORDER,
}

VALID_THEMES = {"dark", "oled", "light", "system"}
VALID_ACCENTS = {"indigo", "violet", "ocean", "emerald", "rose", "amber", "monochrome", "custom"}
VALID_PROJECT_STATUSES = {"planning", "active", "on_hold", "completed", "archived"}
VALID_PRIORITIES = {"low", "medium", "high"}
VALID_MILESTONE_STATUSES = {"planned", "active", "completed"}

GIT_TIMEOUT_SEC = 5
GIT_CACHE_TTL_SEC = 20
GIT_MAX_WORKERS = 6

ARTIFACT_DIR_CATEGORIES = {
    "node_modules": "Node.js Dependencies",
    ".venv": "Python Virtualenv",
    "venv": "Python Virtualenv",
    "target": "Rust / JVM Build Output",
    "build": "Build Output",
    "dist": "Distribution Output",
    ".dart_tool": "Dart / Flutter Cache",
    "__pycache__": "Python Bytecode Cache",
    ".pytest_cache": "pytest Cache",
    ".mypy_cache": "mypy Cache",
    ".gradle": "Gradle Cache",
    ".next": "Next.js Build Cache",
}

EXCLUDED_DIR_NAMES = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    "build",
    "dist",
    "target",
    ".next",
    ".nuxt",
    ".dart_tool",
    ".gradle",
    ".idea",
    ".vscode",
    "coverage",
    ".pytest_cache",
    ".mypy_cache",
}

SENSITIVE_FILE_NAMES = {
    ".env",
    ".env.local",
    ".env.development",
    ".env.production",
    ".env.staging",
    ".env.test",
    "credentials.json",
    "service-account.json",
    "secrets.json",
    "secrets.yaml",
    "secrets.yml",
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
    ".npmrc",
    ".pypirc",
    ".netrc",
    ".git-credentials",
    "token.txt",
    "apikey.txt",
}

SENSITIVE_EXTENSIONS = {
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".keystore",
    ".jks",
    ".kdbx",
    ".crt",
    ".cer",
    ".der",
}

BINARY_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".tiff",
    ".mp3", ".mp4", ".wav", ".avi", ".mov", ".mkv", ".flac",
    ".zip", ".tar", ".gz", ".bz2", ".xz", ".7z", ".rar",
    ".exe", ".dll", ".so", ".dylib", ".bin", ".obj", ".o", ".lib", ".a",
    ".pyc", ".pyo", ".class", ".jar", ".war",
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".db", ".sqlite", ".sqlite3", ".woff", ".woff2", ".ttf", ".otf", ".eot",
}

EXAMPLE_COMMANDS = [
    {
        "name": "Git Status (Short)",
        "command": "git status -sb",
        "description": "Show branch tracking info and concise working tree changes.",
        "category": "Git",
        "is_example": 1,
        "favorite": 1,
    },
    {
        "name": "Git Recent Log Graph",
        "command": "git log --oneline --graph --decorate -n 20",
        "description": "Inspect the last 20 commits with branch and tag decorations.",
        "category": "Git",
        "is_example": 1,
        "favorite": 0,
    },
    {
        "name": "Python Virtual Environment",
        "command": "python -m venv .venv && .\\.venv\\Scripts\\Activate.ps1",
        "description": "Create and activate a local Python virtual environment on Windows.",
        "category": "Python",
        "is_example": 1,
        "favorite": 0,
    },
    {
        "name": "Python Unittest Discovery",
        "command": "python -m unittest discover -s tests -v",
        "description": "Run all unittest test suites with verbose output.",
        "category": "Python",
        "is_example": 1,
        "favorite": 0,
    },
    {
        "name": "Flutter Run (Windows)",
        "command": "flutter run -d windows",
        "description": "Build and launch the Flutter application on Windows desktop.",
        "category": "Flutter",
        "is_example": 1,
        "favorite": 0,
    },
    {
        "name": "Flutter Analyze & Test",
        "command": "flutter analyze && flutter test",
        "description": "Run static analysis followed by the Flutter test suite.",
        "category": "Flutter",
        "is_example": 1,
        "favorite": 0,
    },
    {
        "name": "Rust Cargo Check",
        "command": "cargo check --all-targets",
        "description": "Fast type-checking across binaries, libraries, and tests.",
        "category": "Rust",
        "is_example": 1,
        "favorite": 0,
    },
    {
        "name": "Rust Cargo Test",
        "command": "cargo test -- --nocapture",
        "description": "Execute Rust tests while displaying stdout output.",
        "category": "Rust",
        "is_example": 1,
        "favorite": 0,
    },
]
