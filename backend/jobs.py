"""Lightweight bounded background job runner with deduplication and cancellation."""

from __future__ import annotations

import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class JobRecord:
    id: str
    kind: str
    label: str
    key: str
    status: str = "queued"  # queued | running | completed | failed | cancelled
    progress: float = 0.0
    message: str = ""
    result: Any = None
    error: str | None = None
    created_at: float = field(default_factory=time.time)
    started_at: float | None = None
    finished_at: float | None = None
    cancel_event: threading.Event = field(default_factory=threading.Event)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "label": self.label,
            "status": self.status,
            "progress": round(self.progress, 3),
            "message": self.message,
            "result": self.result if self.status == "completed" else None,
            "error": self.error,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
        }


class JobManager:
    """Thread-safe bounded job pool preventing duplicate concurrent jobs."""

    def __init__(self, max_workers: int = 3, max_history: int = 30) -> None:
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="devdesk-job")
        self._lock = threading.RLock()
        self._jobs: dict[str, JobRecord] = {}
        self._active_by_key: dict[str, str] = {}
        self._max_history = max_history

    def submit(
        self,
        *,
        kind: str,
        label: str,
        key: str,
        fn: Callable[[Callable[[float, str], None], threading.Event], Any],
    ) -> tuple[dict[str, Any], bool]:
        """Submit a background job. Returns (job_dict, created)."""
        with self._lock:
            existing_id = self._active_by_key.get(key)
            if existing_id and existing_id in self._jobs:
                existing = self._jobs[existing_id]
                if existing.status in ("queued", "running"):
                    return existing.to_dict(), False

            job_id = uuid.uuid4().hex[:12]
            rec = JobRecord(id=job_id, kind=kind, label=label, key=key)
            self._jobs[job_id] = rec
            self._active_by_key[key] = job_id
            self._prune_locked()

        def update_progress(pct: float, msg: str = "") -> None:
            with self._lock:
                rec.progress = max(0.0, min(1.0, float(pct)))
                if msg:
                    rec.message = msg

        def runner() -> None:
            with self._lock:
                if rec.cancel_event.is_set():
                    rec.status = "cancelled"
                    rec.finished_at = time.time()
                    self._active_by_key.pop(key, None)
                    return
                rec.status = "running"
                rec.started_at = time.time()
            try:
                res = fn(update_progress, rec.cancel_event)
                with self._lock:
                    if rec.cancel_event.is_set():
                        rec.status = "cancelled"
                        rec.message = "Cancelled"
                    else:
                        rec.status = "completed"
                        rec.progress = 1.0
                        rec.result = res
                        rec.message = rec.message or "Done"
                    rec.finished_at = time.time()
                    self._active_by_key.pop(key, None)
            except Exception as exc:
                with self._lock:
                    rec.status = "failed"
                    rec.error = str(exc)
                    rec.finished_at = time.time()
                    self._active_by_key.pop(key, None)

        self._executor.submit(runner)
        return rec.to_dict(), True

    def get(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            rec = self._jobs.get(job_id)
            return rec.to_dict() if rec else None

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            items = sorted(self._jobs.values(), key=lambda r: r.created_at, reverse=True)
            return [r.to_dict() for r in items[:20]]

    def cancel(self, job_id: str) -> bool:
        with self._lock:
            rec = self._jobs.get(job_id)
            if not rec:
                return False
            if rec.status in ("queued", "running"):
                rec.cancel_event.set()
                rec.message = "Cancelling…"
                return True
            return False

    def _prune_locked(self) -> None:
        if len(self._jobs) <= self._max_history:
            return
        completed = [
            r for r in self._jobs.values() if r.status in ("completed", "failed", "cancelled")
        ]
        completed.sort(key=lambda r: r.created_at)
        for rec in completed[: max(0, len(self._jobs) - self._max_history)]:
            self._jobs.pop(rec.id, None)

    def shutdown(self) -> None:
        with self._lock:
            for rec in self._jobs.values():
                rec.cancel_event.set()
        self._executor.shutdown(wait=False)
