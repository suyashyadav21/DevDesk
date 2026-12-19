"""Read-only Git CLI wrapper with safe subprocess calls, timeouts, and TTL caching."""

from __future__ import annotations

import os
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import GIT_CACHE_TTL_SEC, GIT_MAX_WORKERS, GIT_TIMEOUT_SEC
from .security import redact_remote_url

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def _run_git(repo_path: Path, args: list[str], timeout: int = GIT_TIMEOUT_SEC) -> tuple[int, str, str]:
    """Run a strictly read-only git command with shell=False, timeout, and repo-hook guards."""
    cmd = [
        "git",
        "-c", "color.ui=false",
        "-c", "core.fsmonitor=false",
        "-c", "core.pager=cat",
        "-c", "gc.auto=0",
        *args,
    ]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(repo_path),
            shell=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        return -1, "", "Git command timed out"
    except FileNotFoundError:
        return -2, "", "Git CLI not found in PATH"
    except OSError as exc:
        return -3, "", str(exc)


def _empty_status(path: str, *, exists: bool, is_git: bool, error: str | None = None) -> dict[str, Any]:
    return {
        "path": path,
        "exists": exists,
        "is_git": is_git,
        "branch": "",
        "local_branches": [],
        "upstream": "",
        "ahead": 0,
        "behind": 0,
        "ahead_behind_note": "Based on locally known upstream references",
        "is_dirty": False,
        "needs_attention": False,
        "attention_reasons": [],
        "staged_count": 0,
        "unstaged_count": 0,
        "untracked_count": 0,
        "uncommitted_files": [],
        "untracked_files": [],
        "remote_url": "",
        "latest_commit": None,
        "recent_commits": [],
        "inactivity_days": None,
        "error": error,
        "checked_at": time.time(),
    }


def _parse_commits(raw: str) -> list[dict[str, str]]:
    commits: list[dict[str, str]] = []
    if not raw.strip():
        return commits
    for line in raw.strip().splitlines():
        parts = line.split("\x1f")
        if len(parts) < 5:
            continue
        commits.append(
            {
                "hash": parts[0].strip(),
                "short_hash": parts[1].strip(),
                "author": parts[2].strip(),
                "date": parts[3].strip(),
                "subject": parts[4].strip(),
            }
        )
    return commits


def get_repo_status_uncached(raw_path: str, commit_limit: int = 25) -> dict[str, Any]:
    """Inspect a repository using strictly read-only git commands."""
    repo_path = Path(raw_path)
    if not repo_path.exists() or not repo_path.is_dir():
        return _empty_status(raw_path, exists=False, is_git=False, error="Directory missing or inaccessible")

    rc, out, err = _run_git(repo_path, ["rev-parse", "--is-inside-work-tree"])
    if rc != 0 or out.strip().lower() != "true":
        return _empty_status(raw_path, exists=True, is_git=False, error="Not a Git repository")

    result = _empty_status(raw_path, exists=True, is_git=True)

    # Current branch
    rc, branch_out, _ = _run_git(repo_path, ["branch", "--show-current"])
    branch = branch_out.strip() if rc == 0 else ""
    if not branch:
        rc, head_out, _ = _run_git(repo_path, ["rev-parse", "--short", "HEAD"])
        branch = f"detached@{head_out.strip()}" if rc == 0 and head_out.strip() else "(unborn)"
    result["branch"] = branch

    # Local branches list
    rc, br_list_out, _ = _run_git(repo_path, ["for-each-ref", "--format=%(refname:short)", "refs/heads"])
    if rc == 0 and br_list_out.strip():
        result["local_branches"] = [b.strip() for b in br_list_out.splitlines() if b.strip()][:30]

    # Upstream & ahead/behind (strictly local refs, never fetches)
    rc, up_out, _ = _run_git(repo_path, ["rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"])
    if rc == 0 and up_out.strip():
        result["upstream"] = up_out.strip()
        rc_ab, ab_out, _ = _run_git(repo_path, ["rev-list", "--left-right", "--count", "HEAD...@{u}"])
        if rc_ab == 0 and ab_out.strip():
            parts = ab_out.strip().split()
            if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                result["ahead"] = int(parts[0])
                result["behind"] = int(parts[1])

    # Working tree status
    rc, st_out, st_err = _run_git(repo_path, ["status", "--porcelain=v1", "-uall"])
    if rc == 0:
        uncommitted: list[dict[str, str]] = []
        untracked: list[str] = []
        staged_count = 0
        unstaged_count = 0
        for line in st_out.splitlines():
            if len(line) < 4:
                continue
            code = line[:2]
            file_rel = line[3:].strip()
            if code == "??":
                untracked.append(file_rel)
            else:
                if code[0] != " ":
                    staged_count += 1
                if code[1] != " ":
                    unstaged_count += 1
                uncommitted.append({"status": code.strip() or code, "file": file_rel})
        result["staged_count"] = staged_count
        result["unstaged_count"] = unstaged_count
        result["untracked_count"] = len(untracked)
        result["uncommitted_files"] = uncommitted[:100]
        result["untracked_files"] = untracked[:100]
        result["is_dirty"] = bool(uncommitted or untracked)
    elif st_err:
        result["error"] = st_err.strip()

    # Remote URL (redacted)
    rc, rem_out, _ = _run_git(repo_path, ["remote", "get-url", "origin"])
    if rc == 0 and rem_out.strip():
        result["remote_url"] = redact_remote_url(rem_out.strip())
    else:
        rc, rems_out, _ = _run_git(repo_path, ["remote"])
        if rc == 0 and rems_out.strip():
            first_remote = rems_out.strip().splitlines()[0].strip()
            rc2, rem_url, _ = _run_git(repo_path, ["remote", "get-url", first_remote])
            if rc2 == 0 and rem_url.strip():
                result["remote_url"] = redact_remote_url(rem_url.strip())

    # Recent commits
    fmt = "%H%x1f%h%x1f%an%x1f%aI%x1f%s"
    rc, log_out, _ = _run_git(repo_path, ["log", f"-n{max(1, min(commit_limit, 60))}", f"--pretty=format:{fmt}"])
    if rc == 0:
        commits = _parse_commits(log_out)
        result["recent_commits"] = commits
        if commits:
            result["latest_commit"] = commits[0]
            try:
                latest_dt = datetime.fromisoformat(commits[0]["date"])
                delta = datetime.now(timezone.utc) - latest_dt.astimezone(timezone.utc)
                result["inactivity_days"] = max(0, delta.days)
            except ValueError:
                result["inactivity_days"] = None

    # Attention indicators
    reasons: list[str] = []
    if result["staged_count"] > 0 or result["unstaged_count"] > 0:
        reasons.append(f"{result['staged_count'] + result['unstaged_count']} uncommitted change(s)")
    if result["untracked_count"] > 0:
        reasons.append(f"{result['untracked_count']} untracked file(s)")
    if result["ahead"] > 0:
        reasons.append(f"{result['ahead']} commit(s) ahead (local ref)")
    if result["behind"] > 0:
        reasons.append(f"{result['behind']} commit(s) behind (local ref)")
    result["attention_reasons"] = reasons
    result["needs_attention"] = bool(reasons)

    return result


class GitStatusCache:
    """In-memory TTL cache for repository Git status so slow repos never block UI."""

    def __init__(self, ttl_sec: int = GIT_CACHE_TTL_SEC) -> None:
        self.ttl_sec = ttl_sec
        self._lock = threading.RLock()
        self._cache: dict[str, dict[str, Any]] = {}

    def invalidate(self, path: str | None = None) -> None:
        with self._lock:
            if path is None:
                self._cache.clear()
            else:
                self._cache.pop(path.lower(), None)

    def get(self, path: str, *, force_refresh: bool = False, commit_limit: int = 25) -> dict[str, Any]:
        key = path.lower()
        now = time.time()
        if not force_refresh:
            with self._lock:
                entry = self._cache.get(key)
                if entry and (now - entry.get("checked_at", 0)) < self.ttl_sec:
                    if len(entry.get("recent_commits", [])) >= min(commit_limit, 1) or not entry.get("is_git"):
                        return entry
        data = get_repo_status_uncached(path, commit_limit=commit_limit)
        with self._lock:
            self._cache[key] = data
        return data

    def get_many(self, paths: list[str], *, force_refresh: bool = False) -> dict[str, dict[str, Any]]:
        if not paths:
            return {}
        results: dict[str, dict[str, Any]] = {}
        to_fetch: list[str] = []
        now = time.time()

        if not force_refresh:
            with self._lock:
                for p in paths:
                    entry = self._cache.get(p.lower())
                    if entry and (now - entry.get("checked_at", 0)) < self.ttl_sec:
                        results[p] = entry
                    else:
                        to_fetch.append(p)
        else:
            to_fetch = list(paths)

        if to_fetch:
            workers = min(GIT_MAX_WORKERS, len(to_fetch))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                future_map = {pool.submit(get_repo_status_uncached, p): p for p in to_fetch}
                for fut, p in future_map.items():
                    try:
                        data = fut.result(timeout=GIT_TIMEOUT_SEC * 4)
                    except Exception as exc:
                        data = _empty_status(p, exists=False, is_git=False, error=str(exc))
                    results[p] = data
                    with self._lock:
                        self._cache[p.lower()] = data
        return results
