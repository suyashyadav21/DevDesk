"""Security utilities: CSRF tokens, Origin validation, path checks, URL redaction, secret hints."""

from __future__ import annotations

import os
import re
import secrets
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse, urlunparse

from .config import (
    EXCLUDED_DIR_NAMES,
    SENSITIVE_EXTENSIONS,
    SENSITIVE_FILE_NAMES,
)

HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

_SECRET_PATTERNS = [
    ("OpenAI-style API key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("GitHub personal token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("AWS access key ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("JWT token", re.compile(r"\beyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{10,}\b")),
    ("Generic password/secret assignment", re.compile(r"(?i)\b(?:password|secret|api_key|apikey|access_token)\s*[:=]\s*['\"]?[^\s'\"]{8,}")),
]


class SecurityError(ValueError):
    """Raised when a security validation check fails."""


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def verify_csrf_token(expected: str, provided: str | None) -> bool:
    if not expected or not provided:
        return False
    return secrets.compare_digest(expected, provided)


def is_allowed_origin(origin: str | None, port: int) -> bool:
    if not origin:
        return True
    parsed = urlparse(origin)
    if parsed.scheme not in ("http", "https"):
        return False
    if parsed.hostname not in ("127.0.0.1", "localhost"):
        return False
    if parsed.port is not None and parsed.port != port:
        return False
    return True


def is_allowed_host(host_header: str | None, port: int) -> bool:
    if not host_header:
        return False
    host = host_header.strip().lower()
    allowed = {
        f"127.0.0.1:{port}",
        f"localhost:{port}",
        "127.0.0.1",
        "localhost",
    }
    return host in allowed


def validate_hex_color(value: str | None, fallback: str = "#818CF8") -> str:
    if isinstance(value, str) and HEX_COLOR_RE.match(value.strip()):
        return value.strip().upper()
    return fallback


def normalize_path(raw_path: str) -> Path:
    if not raw_path or not isinstance(raw_path, str):
        raise SecurityError("Path must be a non-empty string.")
    if "\x00" in raw_path:
        raise SecurityError("Invalid null byte in path.")
    cleaned = raw_path.strip()
    if len(cleaned) > 1024:
        raise SecurityError("Path exceeds maximum allowed length.")
    return Path(os.path.normpath(cleaned)).resolve(strict=False)


def is_path_within(candidate: Path, root: Path) -> bool:
    try:
        candidate.resolve(strict=False).relative_to(root.resolve(strict=False))
        return True
    except ValueError:
        return False


def validate_directory_path(
    raw_path: str,
    *,
    must_exist: bool = True,
    allowed_roots: Iterable[Path] | None = None,
) -> Path:
    resolved = normalize_path(raw_path)
    if allowed_roots is not None:
        roots = [r.resolve(strict=False) for r in allowed_roots]
        if roots and not any(is_path_within(resolved, r) for r in roots):
            raise SecurityError("Path is outside the allowed directory.")
    if must_exist:
        if not resolved.exists():
            raise SecurityError("Directory does not exist.")
        if not resolved.is_dir():
            raise SecurityError("Path is not a directory.")
    return resolved


def is_sensitive_filename(name: str) -> bool:
    lower = name.lower()
    if lower in SENSITIVE_FILE_NAMES:
        return True
    if lower.startswith(".env.") or lower.startswith(".env"):
        return True
    if any(token in lower for token in ("secret", "credential", "private_key", "private-key", "apikey", "api_key")):
        _, ext = os.path.splitext(lower)
        if ext in ("", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".env", ".txt", ".key", ".pem"):
            return True
    _, ext = os.path.splitext(lower)
    if ext in SENSITIVE_EXTENSIONS:
        return True
    return False


def is_excluded_dirname(name: str) -> bool:
    return name.lower() in {d.lower() for d in EXCLUDED_DIR_NAMES}


def redact_remote_url(url: str | None) -> str:
    """Redact embedded usernames, passwords, and tokens from Git remote URLs."""
    if not url:
        return ""
    raw = url.strip()
    if not raw:
        return ""

    if "://" in raw:
        try:
            parsed = urlparse(raw)
            if parsed.username or parsed.password:
                netloc = parsed.hostname or ""
                if parsed.port:
                    netloc = f"{netloc}:{parsed.port}"
                netloc = f"***@{netloc}"
                return urlunparse((parsed.scheme, netloc, parsed.path, parsed.params, "", ""))
            if parsed.query:
                return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, "", ""))
            return raw
        except ValueError:
            return raw

    if "@" in raw and ":" in raw:
        user_part, rest = raw.split("@", 1)
        if ":" in user_part or len(user_part) > 24:
            return f"***@{rest}"
        return raw

    return raw


def detect_likely_secrets(text: str | None) -> list[str]:
    """Conservative heuristic check for likely credentials in user-entered text.

    Does NOT guarantee perfect secret detection; always advise manual review.
    """
    if not text:
        return []
    return [label for label, pattern in _SECRET_PATTERNS if pattern.search(text)]
