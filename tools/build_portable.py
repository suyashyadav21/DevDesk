"""Build a clean, personal-data-free portable DevDesk ZIP archive."""

from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
ARCHIVE = DIST / "DevDesk-v3.5.0-portable.zip"

INCLUDE_DIRS = ("backend", "frontend", "assets", "docs")
INCLUDE_FILES = ("run.bat", "README.md", "LICENSE", "CHANGELOG.md", "AGENTS.md")
EXCLUDE_PARTS = {"__pycache__", ".git", "data", "backups", "dist", ".venv", "venv"}


def build() -> Path:
    DIST.mkdir(parents=True, exist_ok=True)
    count = 0
    with zipfile.ZipFile(ARCHIVE, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fname in INCLUDE_FILES:
            fp = ROOT / fname
            if fp.exists() and fp.is_file():
                zf.write(fp, arcname=f"DevDesk/{fname}")
                count += 1
        for dname in INCLUDE_DIRS:
            dp = ROOT / dname
            if not dp.exists():
                continue
            for item in sorted(dp.rglob("*")):
                if not item.is_file():
                    continue
                if any(part in EXCLUDE_PARTS for part in item.parts):
                    continue
                if item.suffix.lower() in (".pyc", ".pyo", ".db", ".log") or item.name.startswith(".env"):
                    continue
                rel = item.relative_to(ROOT)
                zf.write(item, arcname=f"DevDesk/{rel.as_posix()}")
                count += 1
    print(f"Created {ARCHIVE} ({count} files, {ARCHIVE.stat().st_size:,} bytes)")
    return ARCHIVE


if __name__ == "__main__":
    build()
