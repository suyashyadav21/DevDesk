"""Build a clean, personal-data-free portable DevDesk ZIP archive with SHA-256 checksum."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
ARCHIVE = DIST / "DevDesk-v3.9.0-portable.zip"
CHECKSUM_FILE = DIST / "DevDesk-v3.9.0-portable.zip.sha256"

INCLUDE_DIRS = ("backend", "frontend", "assets", "docs")
INCLUDE_FILES = (
    "run.bat",
    "README.md",
    "USER_GUIDE.md",
    "ARCHITECTURE.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "KNOWN_LIMITATIONS.md",
    "RELEASE_CHECKLIST.md",
    "LICENSE",
    "CHANGELOG.md",
    "AGENTS.md",
)
EXCLUDE_PARTS = {"__pycache__", ".git", "data", "backups", "dist", ".venv", "venv", "scratch"}
EXCLUDE_SUFFIXES = {".pyc", ".pyo", ".db", ".log", ".tmp", ".bak", ".pem", ".key"}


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
                if item.suffix.lower() in EXCLUDE_SUFFIXES or item.name.startswith(".env"):
                    continue
                rel = item.relative_to(ROOT)
                zf.write(item, arcname=f"DevDesk/{rel.as_posix()}")
                count += 1

    digest = hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()
    CHECKSUM_FILE.write_text(f"{digest}  {ARCHIVE.name}\n", encoding="utf-8")
    print(f"Created {ARCHIVE} ({count} files, {ARCHIVE.stat().st_size:,} bytes)")
    print(f"SHA-256: {digest} -> {CHECKSUM_FILE.name}")
    return ARCHIVE


if __name__ == "__main__":
    build()
