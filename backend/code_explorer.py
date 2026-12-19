"""Read-only, security-hardened Local Code Explorer backend.

Every path is validated to stay strictly inside an explicitly registered project
root. Symlinks, Windows junctions/reparse points, sensitive files, binary files,
and oversized files are rejected by default.
"""

from __future__ import annotations

import os
import stat
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

from .config import BINARY_EXTENSIONS, EXCLUDED_DIR_NAMES, GIT_TIMEOUT_SEC
from .security import SecurityError, is_path_within, is_sensitive_filename

FILE_ATTRIBUTE_REPARSE_POINT = 0x0400
MAX_FILE_BYTES = 512 * 1024  # 512 KB cap
MAX_SEARCH_RESULTS = 120
MAX_SEARCH_FILES = 600
MAX_SEARCH_DEPTH = 6
MAX_DIFF_CHARS = 80_000
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

LANGUAGE_BY_EXT = {
    ".py": "python",
    ".js": "javascript",
    ".mjs": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".rs": "rust",
    ".kt": "kotlin",
    ".kts": "kotlin",
    ".dart": "dart",
    ".java": "java",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".cc": "cpp",
    ".html": "html",
    ".htm": "html",
    ".css": "css",
    ".sql": "sql",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".md": "markdown",
    ".ps1": "powershell",
    ".sh": "bash",
    ".bash": "bash",
    ".bat": "batch",
    ".txt": "text",
    ".xml": "xml",
    ".svg": "xml",
    ".ini": "ini",
    ".cfg": "ini",
    ".gitignore": "text",
}

EXTRA_EXCLUDED_EXTS = {".db", ".sqlite", ".sqlite3", ".log", ".shm", ".wal"}


def _is_reparse_or_symlink(path: Path) -> bool:
    try:
        if os.path.islink(str(path)):
            return True
        st = os.lstat(str(path))
        if stat.S_ISLNK(st.st_mode):
            return True
        if getattr(st, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT:
            return True
    except OSError:
        return True
    return False


def _is_excluded_entry(name: str, is_dir: bool, ext: str = "") -> bool:
    lower = name.lower()
    if is_dir:
        return lower in EXCLUDED_DIR_NAMES or lower in {".credentials", "credentials", "secrets"}
    if is_sensitive_filename(name):
        return True
    if ext.lower() in EXTRA_EXCLUDED_EXTS:
        return True
    return False


def _resolve_safe_rel_path(project_root: str, rel_path: str) -> tuple[Path, Path]:
    """Validate and resolve a relative path strictly inside project_root."""
    raw = rel_path or ""
    if "\x00" in raw:
        raise SecurityError("Null byte rejected in path.")
    if raw.startswith(("\\\\", "//")):
        raise SecurityError("UNC and device paths are not allowed.")
    if ":" in raw:
        raise SecurityError("Drive prefixes and alternate data streams are not allowed.")
    cleaned = raw.replace("\\", "/").lstrip("/")
    parts = [p for p in cleaned.split("/") if p and p != "."]
    if any(p == ".." for p in parts):
        raise SecurityError("Path traversal rejected.")

    root = Path(project_root).resolve(strict=True)
    # Walk segments checking for symlinks/junctions and excluded dirs/files
    current = root
    for idx, part in enumerate(parts):
        nxt = current / part
        if _is_reparse_or_symlink(nxt):
            raise SecurityError("Symlink or reparse point rejected.")
        if not nxt.exists():
            raise SecurityError("Path does not exist.")
        is_dir = nxt.is_dir()
        if _is_excluded_entry(part, is_dir, nxt.suffix if not is_dir else ""):
            raise SecurityError(f"Access to excluded path '{part}' is blocked.")
        current = nxt

    resolved = current.resolve(strict=True)
    if not is_path_within(resolved, root):
        raise SecurityError("Resolved path escapes project root.")
    return root, resolved


def _is_probably_binary(raw: bytes) -> bool:
    if b"\x00" in raw[:4096]:
        return True
    return False


def list_directory(project_root: str, rel_path: str = "") -> dict[str, Any]:
    root, target = _resolve_safe_rel_path(project_root, rel_path)
    if not target.is_dir():
        raise SecurityError("Target is not a directory.")

    items: list[dict[str, Any]] = []
    try:
        entries = sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
    except OSError as exc:
        raise SecurityError(f"Unable to read directory: {exc}") from exc

    for entry in entries:
        if _is_reparse_or_symlink(entry):
            continue
        try:
            is_dir = entry.is_dir()
            ext = "" if is_dir else entry.suffix.lower()
            if _is_excluded_entry(entry.name, is_dir, ext):
                continue
            rel = entry.relative_to(root).as_posix()
            st = entry.stat(follow_symlinks=False)
            items.append(
                {
                    "name": entry.name,
                    "rel_path": rel,
                    "is_dir": is_dir,
                    "size_bytes": 0 if is_dir else int(st.st_size),
                    "language": "" if is_dir else LANGUAGE_BY_EXT.get(ext, "binary" if ext in BINARY_EXTENSIONS else "text"),
                    "is_binary": (not is_dir) and ext in BINARY_EXTENSIONS,
                }
            )
        except OSError:
            continue

    return {
        "rel_path": "" if target == root else target.relative_to(root).as_posix(),
        "entries": items[:400],
        "truncated": len(items) > 400,
    }


def read_source_file(project_root: str, rel_path: str) -> dict[str, Any]:
    if not rel_path or not rel_path.strip():
        raise SecurityError("File path is required.")
    root, target = _resolve_safe_rel_path(project_root, rel_path)
    if not target.is_file():
        raise SecurityError("Target is not a file.")

    ext = target.suffix.lower()
    st = target.stat(follow_symlinks=False)
    if ext in BINARY_EXTENSIONS:
        return {
            "rel_path": target.relative_to(root).as_posix(),
            "abs_path": str(target),
            "name": target.name,
            "size_bytes": int(st.st_size),
            "is_binary": True,
            "language": "binary",
            "content": "",
            "line_count": 0,
            "error": "Binary file preview is disabled.",
        }

    if st.st_size > MAX_FILE_BYTES:
        raise SecurityError(f"File exceeds {MAX_FILE_BYTES // 1024} KB safety limit ({st.st_size:,} bytes).")

    raw = target.read_bytes()
    if _is_probably_binary(raw):
        return {
            "rel_path": target.relative_to(root).as_posix(),
            "abs_path": str(target),
            "name": target.name,
            "size_bytes": int(st.st_size),
            "is_binary": True,
            "language": "binary",
            "content": "",
            "line_count": 0,
            "error": "Binary content detected (null bytes). Preview disabled.",
        }

    text = raw.decode("utf-8", errors="replace")
    lang = LANGUAGE_BY_EXT.get(ext, "text")
    return {
        "rel_path": target.relative_to(root).as_posix(),
        "abs_path": str(target),
        "name": target.name,
        "size_bytes": int(st.st_size),
        "encoding": "utf-8",
        "is_binary": False,
        "language": lang,
        "content": text,
        "line_count": text.count("\n") + (1 if text else 0),
    }


def search_project_text(
    project_root: str,
    query: str,
    *,
    case_sensitive: bool = False,
    extensions: list[str] | None = None,
    path_filter: str = "",
    max_results: int = MAX_SEARCH_RESULTS,
    cancel_event: threading.Event | None = None,
) -> dict[str, Any]:
    q = (query or "").strip()
    if len(q) < 2:
        raise ValueError("Search query must be at least 2 characters.")
    root = Path(project_root).resolve(strict=True)
    needle = q if case_sensitive else q.lower()
    ext_set = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in (extensions or []) if e.strip()}
    pf = (path_filter or "").strip().lower().replace("\\", "/")

    matches: list[dict[str, Any]] = []
    files_scanned = 0
    truncated = False
    t0 = time.perf_counter()

    stack: list[tuple[Path, int]] = [(root, 0)]
    while stack:
        if cancel_event and cancel_event.is_set():
            truncated = True
            break
        if len(matches) >= max_results or files_scanned >= MAX_SEARCH_FILES:
            truncated = True
            break
        current, depth = stack.pop()
        if depth > MAX_SEARCH_DEPTH:
            continue
        try:
            with os.scandir(str(current)) as it:
                for entry in it:
                    if cancel_event and cancel_event.is_set():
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
                        if depth + 1 <= MAX_SEARCH_DEPTH:
                            stack.append((ep, depth + 1))
                        continue
                    if ext in BINARY_EXTENSIONS:
                        continue
                    if ext_set and ext not in ext_set:
                        continue
                    rel = ep.relative_to(root).as_posix()
                    if pf and pf not in rel.lower():
                        continue
                    try:
                        st = entry.stat(follow_symlinks=False)
                        if st.st_size > MAX_FILE_BYTES:
                            continue
                        raw = ep.read_bytes()
                        if _is_probably_binary(raw):
                            continue
                        text = raw.decode("utf-8", errors="replace")
                    except OSError:
                        continue
                    files_scanned += 1
                    for line_no, line in enumerate(text.splitlines(), start=1):
                        hay = line if case_sensitive else line.lower()
                        if needle in hay:
                            matches.append(
                                {
                                    "rel_path": rel,
                                    "line": line_no,
                                    "snippet": line.strip()[:180],
                                    "language": LANGUAGE_BY_EXT.get(ext, "text"),
                                }
                            )
                            if len(matches) >= max_results:
                                truncated = True
                                break
                    if len(matches) >= max_results:
                        break
        except OSError:
            continue

    return {
        "query": q,
        "matches": matches,
        "files_scanned": files_scanned,
        "truncated": truncated,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
        "limits": {"max_results": max_results, "max_files": MAX_SEARCH_FILES, "max_depth": MAX_SEARCH_DEPTH},
    }


def _unquote_git_path(raw: str) -> str:
    """Best-effort unquote of Git C-style quoted paths."""
    s = raw.strip()
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        s = s[1:-1]
        s = s.replace('\\"', '"').replace("\\\\", "\\").replace("\\t", "\t").replace("\\n", "\n")
    return s


def _is_sensitive_diff_path(rel_path: str) -> bool:
    cleaned = _unquote_git_path(rel_path).replace("\\", "/").strip()
    if cleaned in ("/dev/null", "dev/null", ""):
        return False
    if cleaned.startswith(("a/", "b/")):
        cleaned = cleaned[2:]
    parts = [p for p in cleaned.split("/") if p and p != "."]
    if not parts:
        return False
    # Check any parent directory segments against excluded dirs
    for parent in parts[:-1]:
        if _is_excluded_entry(parent, True, ""):
            return True
    name = parts[-1]
    return _is_excluded_entry(name, False, Path(name).suffix)


def _diff_block_is_sensitive(block_lines: list[str]) -> bool:
    """Return True if any header line in a unified diff block references a sensitive path."""
    for ln in block_lines:
        if ln.startswith("@@ "):
            break
        if ln.startswith("diff --git "):
            # Split quoted or unquoted a/... b/... header conservatively
            rest = ln[len("diff --git "):].strip()
            for token_sep in (' "b/', " b/"):
                if token_sep in rest:
                    left, right = rest.split(token_sep, 1)
                    if _is_sensitive_diff_path(left) or _is_sensitive_diff_path("b/" + right):
                        return True
                    break
        elif ln.startswith(("rename from ", "rename to ", "copy from ", "copy to ")):
            path_part = ln.split(" ", 2)[2].strip()
            if _is_sensitive_diff_path(path_part):
                return True
        elif ln.startswith(("--- ", "+++ ")):
            path_part = ln[4:].strip()
            if _is_sensitive_diff_path(path_part):
                return True
    return False


def _filter_sensitive_diff(raw_diff: str) -> tuple[str, int]:
    """Strip unified diff sections belonging to sensitive/excluded or renamed-from-sensitive files."""
    if not raw_diff:
        return "", 0
    blocks: list[list[str]] = []
    current: list[str] = []
    for line in raw_diff.splitlines(keepends=True):
        if line.startswith("diff --git "):
            if current:
                blocks.append(current)
            current = [line]
        else:
            current.append(line)
    if current:
        blocks.append(current)

    kept_blocks: list[str] = []
    redacted_count = 0
    for block in blocks:
        if _diff_block_is_sensitive(block):
            redacted_count += 1
        else:
            kept_blocks.append("".join(block))
    return "".join(kept_blocks), redacted_count


def get_git_diff(project_root: str, *, staged: bool = False, rel_path: str | None = None) -> dict[str, Any]:
    """Read-only Git diff output bounded during collection, with fsmonitor/extdiff guards & sensitive filtering."""
    root = Path(project_root).resolve(strict=True)
    args = [
        "git",
        "-c", "color.ui=false",
        "-c", "core.fsmonitor=false",
        "-c", "core.pager=cat",
        "-c", "core.quotepath=false",
        "-c", "diff.external=",
        "-c", "gc.auto=0",
        "diff",
        "--no-ext-diff",
        "--no-textconv",
    ]
    if staged:
        args.append("--cached")
    if rel_path:
        _, target = _resolve_safe_rel_path(project_root, rel_path)
        args.extend(["--", target.relative_to(root).as_posix()])

    # Bound stdout collection to avoid reading huge diffs into RAM before truncation.
    # Allow extra headroom so sensitive blocks skipped later don't prematurely hide safe hunks.
    collect_limit = MAX_DIFF_CHARS * 4 + 4096
    raw_chunks: list[bytes] = []
    collected = 0
    stream_truncated = False
    stderr_chunks: list[bytes] = []
    stderr_text = ""
    returncode = 0
    proc: subprocess.Popen[bytes] | None = None
    stderr_thread: threading.Thread | None = None
    try:
        proc = subprocess.Popen(
            args,
            cwd=str(root),
            shell=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=CREATE_NO_WINDOW,
        )

        def _drain_stderr(stream) -> None:
            remaining = 4096
            while remaining > 0:
                try:
                    data = stream.read(min(1024, remaining))
                except OSError:
                    break
                if not data:
                    break
                stderr_chunks.append(data)
                remaining -= len(data)
            # Discard any excess stderr so the child never blocks on a full pipe
            try:
                while stream.read(4096):
                    pass
            except OSError:
                pass

        if proc.stderr is not None:
            stderr_thread = threading.Thread(target=_drain_stderr, args=(proc.stderr,), daemon=True)
            stderr_thread.start()

        assert proc.stdout is not None
        deadline = time.monotonic() + GIT_TIMEOUT_SEC
        while True:
            if time.monotonic() > deadline:
                proc.kill()
                return {"diff": "", "truncated": False, "added": 0, "removed": 0, "redacted_files": 0, "error": "Git diff timed out."}
            chunk = proc.stdout.read(min(16384, collect_limit - collected + 1))
            if not chunk:
                break
            collected += len(chunk)
            raw_chunks.append(chunk)
            if collected > collect_limit:
                stream_truncated = True
                proc.kill()
                break
        if proc.poll() is None:
            try:
                proc.wait(timeout=max(0.5, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                proc.kill()
                return {"diff": "", "truncated": False, "added": 0, "removed": 0, "redacted_files": 0, "error": "Git diff timed out."}
        returncode = proc.returncode or 0
        if stderr_thread is not None:
            stderr_thread.join(timeout=1.0)
        stderr_text = b"".join(stderr_chunks).decode("utf-8", errors="replace").strip()
    except OSError as exc:
        return {"diff": "", "truncated": False, "added": 0, "removed": 0, "redacted_files": 0, "error": str(exc)}
    finally:
        if proc is not None:
            if proc.poll() is None:
                try:
                    proc.kill()
                except OSError:
                    pass
            try:
                proc.wait(timeout=2.0)
            except (subprocess.TimeoutExpired, OSError):
                pass
            if proc.stdout is not None:
                try:
                    proc.stdout.close()
                except OSError:
                    pass
            if proc.stderr is not None:
                try:
                    proc.stderr.close()
                except OSError:
                    pass
        if stderr_thread is not None and stderr_thread.is_alive():
            stderr_thread.join(timeout=0.5)

    raw_text = b"".join(raw_chunks).decode("utf-8", errors="replace")
    out, redacted_files = _filter_sensitive_diff(raw_text)
    truncated = stream_truncated or len(out) > MAX_DIFF_CHARS
    if len(out) > MAX_DIFF_CHARS:
        out = out[:MAX_DIFF_CHARS] + "\n... (diff truncated at 80 KB safety limit)"
    elif stream_truncated:
        out = out + "\n... (diff output bounded during collection)"
    added = sum(1 for ln in out.splitlines() if ln.startswith("+") and not ln.startswith("+++"))
    removed = sum(1 for ln in out.splitlines() if ln.startswith("-") and not ln.startswith("---"))
    return {
        "staged": staged,
        "rel_path": rel_path or "",
        "diff": out,
        "added": added,
        "removed": removed,
        "redacted_files": redacted_files,
        "truncated": truncated,
        "error": stderr_text if (returncode != 0 and not stream_truncated) else None,
    }
