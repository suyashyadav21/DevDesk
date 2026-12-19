"""DevDesk v3.0 parameterized SQLite CRUD repository."""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any

from .db import Database, utc_now_iso

VALID_AGENT_TASK_STATUSES = {
    "planned",
    "running",
    "awaiting_approval",
    "completed",
    "failed",
    "needs_review",
}
VALID_BOARD_STATUSES = {"backlog", "todo", "in_progress", "review", "completed"}


def _json_list(raw: str | None) -> list[Any]:
    if not raw:
        return []
    try:
        v = json.loads(raw)
        return v if isinstance(v, list) else []
    except json.JSONDecodeError:
        return []


def _to_tags(raw: Any) -> list[str]:
    if isinstance(raw, str):
        return [x.strip() for x in raw.split(",") if x.strip()]
    if isinstance(raw, list):
        return [str(x).strip() for x in raw if str(x).strip()]
    return []


class V3Repository:
    """Thin parameterized repository sharing the main Database connection lock."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def _conn(self):
        return self.db._connect()

    # ── AI Agent Profiles ────────────────────────────────────────────────────

    def list_agent_profiles(self) -> list[dict[str, Any]]:
        with self.db._lock:
            c = self._conn()
            try:
                rows = c.execute("SELECT * FROM agent_profiles ORDER BY is_builtin DESC, display_name COLLATE NOCASE ASC").fetchall()
                out = []
                for r in rows:
                    d = dict(r)
                    d["is_builtin"] = bool(d.get("is_builtin"))
                    out.append(d)
                return out
            finally:
                c.close()

    def upsert_agent_profile(self, data: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        raw_id = str(data.get("id") or data.get("display_name") or "custom").strip().lower()
        pid = re.sub(r"[^a-z0-9_-]+", "-", raw_id).strip("-")[:32] or "custom"
        with self.db._lock:
            c = self._conn()
            try:
                c.execute(
                    """
                    INSERT INTO agent_profiles (id, display_name, provider, model, description, strengths, limitations, preferred_tasks, instructions, context_budget, subscription_info, is_builtin, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        display_name = excluded.display_name,
                        provider = excluded.provider,
                        model = excluded.model,
                        description = excluded.description,
                        strengths = excluded.strengths,
                        limitations = excluded.limitations,
                        preferred_tasks = excluded.preferred_tasks,
                        instructions = excluded.instructions,
                        context_budget = excluded.context_budget,
                        subscription_info = excluded.subscription_info,
                        updated_at = excluded.updated_at
                    """,
                    (
                        pid,
                        str(data.get("display_name") or pid).strip(),
                        str(data.get("provider") or "").strip(),
                        str(data.get("model") or "").strip(),
                        str(data.get("description") or "").strip(),
                        str(data.get("strengths") or "").strip(),
                        str(data.get("limitations") or "").strip(),
                        str(data.get("preferred_tasks") or "").strip(),
                        str(data.get("instructions") or "").strip(),
                        max(1000, min(int(data.get("context_budget") or 12000), 128000)),
                        str(data.get("subscription_info") or "").strip(),
                        now,
                    ),
                )
                c.commit()
                row = c.execute("SELECT * FROM agent_profiles WHERE id = ?", (pid,)).fetchone()
                d = dict(row)
                d["is_builtin"] = bool(d.get("is_builtin"))
                return d
            finally:
                c.close()

    def delete_agent_profile(self, profile_id: str) -> bool:
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute("DELETE FROM agent_profiles WHERE id = ? AND is_builtin = 0", (profile_id,))
                c.commit()
                return cur.rowcount > 0
            finally:
                c.close()

    # ── Manual AI Agent Task Tracker ─────────────────────────────────────────

    def list_agent_tasks(self, *, status: str | None = None, agent_id: str | None = None) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if status and status in VALID_AGENT_TASK_STATUSES:
            clauses.append("t.status = ?")
            params.append(status)
        if agent_id:
            clauses.append("t.agent_id = ?")
            params.append(agent_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.db._lock:
            c = self._conn()
            try:
                rows = c.execute(
                    f"""
                    SELECT t.*, p.name AS project_name
                    FROM agent_tasks t
                    LEFT JOIN projects p ON p.id = t.project_id
                    {where}
                    ORDER BY t.updated_at DESC
                    """,
                    params,
                ).fetchall()
                return [dict(r) for r in rows]
            finally:
                c.close()

    def create_agent_task(self, data: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        status = str(data.get("status") or "planned")
        if status not in VALID_AGENT_TASK_STATUSES:
            status = "planned"
        pid_raw = data.get("project_id")
        pid = int(pid_raw) if pid_raw not in (None, "", 0, "0") else None
        agent_id = str(data.get("agent_id") or "generic").strip()
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute(
                    """
                    INSERT INTO agent_tasks (agent_id, project_id, objective, prompt_markdown, status, started_at, report, verified_results, issues, next_steps, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        agent_id,
                        pid,
                        str(data.get("objective") or "Agent task").strip(),
                        str(data.get("prompt_markdown") or ""),
                        status,
                        now if status == "running" else None,
                        str(data.get("report") or ""),
                        str(data.get("verified_results") or ""),
                        str(data.get("issues") or ""),
                        str(data.get("next_steps") or ""),
                        now,
                        now,
                    ),
                )
                c.execute("UPDATE agent_profiles SET last_used_at = ? WHERE id = ?", (now, agent_id))
                c.commit()
                items = self.list_agent_tasks()
                return next((x for x in items if x["id"] == cur.lastrowid), items[0])
            finally:
                c.close()

    def update_agent_task(self, task_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        now = utc_now_iso()
        updates: list[str] = []
        params: list[Any] = []
        for k in ("objective", "prompt_markdown", "report", "verified_results", "issues", "next_steps", "agent_id"):
            if k in data and isinstance(data[k], str):
                updates.append(f"{k} = ?")
                params.append(data[k])
        if "status" in data and data["status"] in VALID_AGENT_TASK_STATUSES:
            st = data["status"]
            updates.append("status = ?")
            params.append(st)
            if st == "running":
                updates.append("started_at = COALESCE(started_at, ?)")
                params.append(now)
            if st in ("completed", "failed"):
                updates.append("completed_at = ?")
                params.append(now)
        if not updates:
            return None
        updates.append("updated_at = ?")
        params.append(now)
        params.append(task_id)
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute(f"UPDATE agent_tasks SET {', '.join(updates)} WHERE id = ?", params)
                c.commit()
                if cur.rowcount == 0:
                    return None
                items = self.list_agent_tasks()
                return next((x for x in items if x["id"] == task_id), None)
            finally:
                c.close()

    def delete_agent_task(self, task_id: int) -> bool:
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute("DELETE FROM agent_tasks WHERE id = ?", (task_id,))
                c.commit()
                return cur.rowcount > 0
            finally:
                c.close()

    # ── AI Usage & Quota Tracker (manual) ────────────────────────────────────

    def list_quotas(self) -> list[dict[str, Any]]:
        with self.db._lock:
            c = self._conn()
            try:
                rows = c.execute("SELECT * FROM ai_quotas ORDER BY service_name COLLATE NOCASE ASC").fetchall()
                out = []
                for r in rows:
                    item = dict(r)
                    snaps = c.execute(
                        "SELECT * FROM ai_quota_snapshots WHERE quota_id = ? ORDER BY recorded_at ASC LIMIT 30",
                        (item["id"],),
                    ).fetchall()
                    item["snapshots"] = [dict(s) for s in snaps]
                    item["is_low"] = (100.0 - float(item.get("usage_percent") or 0)) <= float(item.get("low_warning_percent") or 20)
                    out.append(item)
                return out
            finally:
                c.close()

    def create_quota(self, data: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        total = float(data["total_quota"]) if data.get("total_quota") not in (None, "") else None
        remaining = float(data["remaining_quota"]) if data.get("remaining_quota") not in (None, "") else None
        usage_pct = float(data.get("usage_percent") or 0)
        if total and total > 0 and remaining is not None:
            usage_pct = max(0.0, min(100.0, ((total - remaining) / total) * 100.0))
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute(
                    """
                    INSERT INTO ai_quotas (service_name, plan_name, quota_type, total_quota, remaining_quota, usage_percent, reset_schedule, reset_at, timezone, low_warning_percent, notes, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(data.get("service_name") or "AI Service").strip(),
                        str(data.get("plan_name") or "").strip(),
                        str(data.get("quota_type") or "percentage").strip(),
                        total,
                        remaining,
                        round(usage_pct, 1),
                        str(data.get("reset_schedule") or "").strip(),
                        data.get("reset_at") or None,
                        str(data.get("timezone") or "local").strip(),
                        float(data.get("low_warning_percent") or 20),
                        str(data.get("notes") or "").strip(),
                        now,
                    ),
                )
                qid = cur.lastrowid
                c.execute(
                    "INSERT INTO ai_quota_snapshots (quota_id, remaining_quota, usage_percent, note, recorded_at) VALUES (?, ?, ?, ?, ?)",
                    (qid, remaining, round(usage_pct, 1), "Initial manual entry", now),
                )
                c.commit()
                return next(q for q in self.list_quotas() if q["id"] == qid)
            finally:
                c.close()

    def update_quota(self, quota_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self.db._lock:
            c = self._conn()
            try:
                cur_row = c.execute("SELECT * FROM ai_quotas WHERE id = ?", (quota_id,)).fetchone()
                if not cur_row:
                    return None
                cur = dict(cur_row)
                total = float(data["total_quota"]) if "total_quota" in data and data["total_quota"] not in (None, "") else cur["total_quota"]
                remaining = float(data["remaining_quota"]) if "remaining_quota" in data and data["remaining_quota"] not in (None, "") else cur["remaining_quota"]
                usage_pct = float(data["usage_percent"]) if "usage_percent" in data and data["usage_percent"] not in (None, "") else cur["usage_percent"]
                if total and total > 0 and remaining is not None and "usage_percent" not in data:
                    usage_pct = max(0.0, min(100.0, ((total - remaining) / total) * 100.0))
                usage_pct = round(max(0.0, min(100.0, usage_pct)), 1)
                c.execute(
                    """
                    UPDATE ai_quotas SET
                        service_name = ?, plan_name = ?, quota_type = ?, total_quota = ?, remaining_quota = ?,
                        usage_percent = ?, reset_schedule = ?, reset_at = ?, timezone = ?, low_warning_percent = ?,
                        notes = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        str(data.get("service_name", cur["service_name"])).strip(),
                        str(data.get("plan_name", cur["plan_name"])).strip(),
                        str(data.get("quota_type", cur["quota_type"])).strip(),
                        total,
                        remaining,
                        usage_pct,
                        str(data.get("reset_schedule", cur["reset_schedule"])).strip(),
                        data.get("reset_at", cur["reset_at"]) or None,
                        str(data.get("timezone", cur["timezone"])).strip(),
                        float(data.get("low_warning_percent", cur["low_warning_percent"])),
                        str(data.get("notes", cur["notes"])).strip(),
                        now,
                        quota_id,
                    ),
                )
                if data.get("record_snapshot", True):
                    c.execute(
                        "INSERT INTO ai_quota_snapshots (quota_id, remaining_quota, usage_percent, note, recorded_at) VALUES (?, ?, ?, ?, ?)",
                        (quota_id, remaining, usage_pct, str(data.get("snapshot_note") or "Manual update"), now),
                    )
                c.commit()
                return next((q for q in self.list_quotas() if q["id"] == quota_id), None)
            finally:
                c.close()

    def delete_quota(self, quota_id: int) -> bool:
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute("DELETE FROM ai_quotas WHERE id = ?", (quota_id,))
                c.commit()
                return cur.rowcount > 0
            finally:
                c.close()

    # ── Knowledge Base ───────────────────────────────────────────────────────

    def list_knowledge(self, *, query: str | None = None, category: str | None = None) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if query:
            like = f"%{query.strip()}%"
            clauses.append("(k.title LIKE ? OR k.content LIKE ? OR k.tags_json LIKE ?)")
            params.extend([like, like, like])
        if category:
            clauses.append("LOWER(k.category) = LOWER(?)")
            params.append(category)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.db._lock:
            c = self._conn()
            try:
                rows = c.execute(
                    f"""
                    SELECT k.*, p.name AS project_name
                    FROM knowledge_entries k
                    LEFT JOIN projects p ON p.id = k.project_id
                    {where}
                    ORDER BY k.is_pinned DESC, k.is_favorite DESC, k.updated_at DESC
                    """,
                    params,
                ).fetchall()
                out = []
                for r in rows:
                    d = dict(r)
                    d["tags"] = _json_list(d.pop("tags_json", "[]"))
                    d["related_ids"] = _json_list(d.pop("related_ids_json", "[]"))
                    d["is_pinned"] = bool(d.get("is_pinned"))
                    d["is_favorite"] = bool(d.get("is_favorite"))
                    out.append(d)
                return out
            finally:
                c.close()

    def create_knowledge(self, data: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        pid_raw = data.get("project_id")
        pid = int(pid_raw) if pid_raw not in (None, "", 0, "0") else None
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute(
                    """
                    INSERT INTO knowledge_entries (project_id, title, category, content, tags_json, related_ids_json, is_pinned, is_favorite, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pid,
                        str(data.get("title") or "Untitled Entry").strip(),
                        str(data.get("category") or "Technical Note").strip(),
                        str(data.get("content") or ""),
                        json.dumps(_to_tags(data.get("tags"))),
                        json.dumps(data.get("related_ids") or []),
                        1 if data.get("is_pinned") else 0,
                        1 if data.get("is_favorite") else 0,
                        now,
                        now,
                    ),
                )
                c.commit()
                return next(x for x in self.list_knowledge() if x["id"] == cur.lastrowid)
            finally:
                c.close()

    def update_knowledge(self, entry_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        updates: list[str] = []
        params: list[Any] = []
        for k in ("title", "category", "content"):
            if k in data and isinstance(data[k], str):
                updates.append(f"{k} = ?")
                params.append(data[k])
        if "project_id" in data:
            val = data["project_id"]
            updates.append("project_id = ?")
            params.append(int(val) if val not in (None, "", 0, "0") else None)
        if "tags" in data:
            updates.append("tags_json = ?")
            params.append(json.dumps(_to_tags(data["tags"])))
        if "related_ids" in data and isinstance(data["related_ids"], list):
            updates.append("related_ids_json = ?")
            params.append(json.dumps(data["related_ids"]))
        for k in ("is_pinned", "is_favorite"):
            if k in data:
                updates.append(f"{k} = ?")
                params.append(1 if data[k] else 0)
        if not updates:
            return None
        updates.append("updated_at = ?")
        params.append(utc_now_iso())
        params.append(entry_id)
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute(f"UPDATE knowledge_entries SET {', '.join(updates)} WHERE id = ?", params)
                c.commit()
                if cur.rowcount == 0:
                    return None
                return next((x for x in self.list_knowledge() if x["id"] == entry_id), None)
            finally:
                c.close()

    def delete_knowledge(self, entry_id: int) -> bool:
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute("DELETE FROM knowledge_entries WHERE id = ?", (entry_id,))
                c.commit()
                return cur.rowcount > 0
            finally:
                c.close()

    # ── Snippet Vault (copy-only) ────────────────────────────────────────────

    def list_snippets(self, *, query: str | None = None, language: str | None = None) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if query:
            like = f"%{query.strip()}%"
            clauses.append("(s.title LIKE ? OR s.code LIKE ? OR s.description LIKE ? OR s.tags_json LIKE ?)")
            params.extend([like, like, like, like])
        if language:
            clauses.append("LOWER(s.language) = LOWER(?)")
            params.append(language)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.db._lock:
            c = self._conn()
            try:
                rows = c.execute(
                    f"""
                    SELECT s.*, p.name AS project_name
                    FROM snippets s
                    LEFT JOIN projects p ON p.id = s.project_id
                    {where}
                    ORDER BY s.is_favorite DESC, s.updated_at DESC
                    """,
                    params,
                ).fetchall()
                out = []
                for r in rows:
                    d = dict(r)
                    d["tags"] = _json_list(d.pop("tags_json", "[]"))
                    d["is_favorite"] = bool(d.get("is_favorite"))
                    out.append(d)
                return out
            finally:
                c.close()

    def create_snippet(self, data: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        pid_raw = data.get("project_id")
        pid = int(pid_raw) if pid_raw not in (None, "", 0, "0") else None
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute(
                    """
                    INSERT INTO snippets (project_id, title, language, description, code, tags_json, is_favorite, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pid,
                        str(data.get("title") or "Untitled Snippet").strip(),
                        str(data.get("language") or "python").strip().lower(),
                        str(data.get("description") or "").strip(),
                        str(data.get("code") or ""),
                        json.dumps(_to_tags(data.get("tags"))),
                        1 if data.get("is_favorite") else 0,
                        now,
                        now,
                    ),
                )
                c.commit()
                return next(x for x in self.list_snippets() if x["id"] == cur.lastrowid)
            finally:
                c.close()

    def update_snippet(self, snippet_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        updates: list[str] = []
        params: list[Any] = []
        for k in ("title", "language", "description", "code"):
            if k in data and isinstance(data[k], str):
                updates.append(f"{k} = ?")
                params.append(data[k].lower() if k == "language" else data[k])
        if "project_id" in data:
            val = data["project_id"]
            updates.append("project_id = ?")
            params.append(int(val) if val not in (None, "", 0, "0") else None)
        if "tags" in data:
            updates.append("tags_json = ?")
            params.append(json.dumps(_to_tags(data["tags"])))
        if "is_favorite" in data:
            updates.append("is_favorite = ?")
            params.append(1 if data["is_favorite"] else 0)
        if not updates:
            return None
        updates.append("updated_at = ?")
        params.append(utc_now_iso())
        params.append(snippet_id)
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute(f"UPDATE snippets SET {', '.join(updates)} WHERE id = ?", params)
                c.commit()
                if cur.rowcount == 0:
                    return None
                return next((x for x in self.list_snippets() if x["id"] == snippet_id), None)
            finally:
                c.close()

    def delete_snippet(self, snippet_id: int) -> bool:
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute("DELETE FROM snippets WHERE id = ?", (snippet_id,))
                c.commit()
                return cur.rowcount > 0
            finally:
                c.close()

    # ── Development Journal ──────────────────────────────────────────────────

    def list_journal(self, *, query: str | None = None, limit: int = 60) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if query:
            like = f"%{query.strip()}%"
            clauses.append("(j.work_completed LIKE ? OR j.challenges LIKE ? OR j.lessons_learned LIKE ? OR j.tags_json LIKE ?)")
            params.extend([like, like, like, like])
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(max(1, min(limit, 200)))
        with self.db._lock:
            c = self._conn()
            try:
                rows = c.execute(
                    f"""
                    SELECT j.*, p.name AS project_name
                    FROM journal_entries j
                    LEFT JOIN projects p ON p.id = j.project_id
                    {where}
                    ORDER BY j.entry_date DESC, j.updated_at DESC
                    LIMIT ?
                    """,
                    params,
                ).fetchall()
                out = []
                for r in rows:
                    d = dict(r)
                    d["tags"] = _json_list(d.pop("tags_json", "[]"))
                    out.append(d)
                return out
            finally:
                c.close()

    def create_journal(self, data: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        entry_date = str(data.get("entry_date") or datetime.now().astimezone().date().isoformat())[:10]
        pid_raw = data.get("project_id")
        pid = int(pid_raw) if pid_raw not in (None, "", 0, "0") else None
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute(
                    """
                    INSERT INTO journal_entries (entry_date, project_id, work_completed, challenges, bugs_solved, lessons_learned, decisions_made, next_steps, tags_json, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        entry_date,
                        pid,
                        str(data.get("work_completed") or ""),
                        str(data.get("challenges") or ""),
                        str(data.get("bugs_solved") or ""),
                        str(data.get("lessons_learned") or ""),
                        str(data.get("decisions_made") or ""),
                        str(data.get("next_steps") or ""),
                        json.dumps(_to_tags(data.get("tags"))),
                        now,
                        now,
                    ),
                )
                c.commit()
                return next(x for x in self.list_journal() if x["id"] == cur.lastrowid)
            finally:
                c.close()

    def delete_journal(self, entry_id: int) -> bool:
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute("DELETE FROM journal_entries WHERE id = ?", (entry_id,))
                c.commit()
                return cur.rowcount > 0
            finally:
                c.close()

    def weekly_journal_summary(self) -> dict[str, Any]:
        cutoff = (datetime.now().astimezone().date() - timedelta(days=6)).isoformat()
        entries = [e for e in self.list_journal(limit=100) if e["entry_date"] >= cutoff]
        return {
            "days_since": cutoff,
            "entry_count": len(entries),
            "projects": sorted({e["project_name"] for e in entries if e.get("project_name")}),
            "markdown": "\n\n".join(
                f"### {e['entry_date']}" + (f" — {e['project_name']}" if e.get("project_name") else "") + "\n"
                + (f"- **Completed:** {e['work_completed']}\n" if e.get("work_completed") else "")
                + (f"- **Bugs Solved:** {e['bugs_solved']}\n" if e.get("bugs_solved") else "")
                + (f"- **Lessons:** {e['lessons_learned']}\n" if e.get("lessons_learned") else "")
                + (f"- **Next Steps:** {e['next_steps']}" if e.get("next_steps") else "")
                for e in entries
            )
            or "No journal entries recorded in the last 7 days.",
        }

    # ── Workspaces ───────────────────────────────────────────────────────────

    def list_workspaces(self) -> list[dict[str, Any]]:
        with self.db._lock:
            c = self._conn()
            try:
                rows = c.execute(
                    """
                    SELECT w.*, p.name AS project_name, p.path AS project_path
                    FROM workspaces w
                    JOIN projects p ON p.id = w.project_id
                    ORDER BY w.name COLLATE NOCASE ASC
                    """
                ).fetchall()
                out = []
                for r in rows:
                    d = dict(r)
                    for k in ("open_explorer", "open_powershell", "open_editor", "start_focus"):
                        d[k] = bool(d.get(k))
                    out.append(d)
                return out
            finally:
                c.close()

    def create_workspace(self, data: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        pid = int(data["project_id"])
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute(
                    """
                    INSERT INTO workspaces (name, project_id, open_explorer, open_powershell, open_editor, start_focus, notes, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(data.get("name") or "Workspace").strip(),
                        pid,
                        1 if data.get("open_explorer", True) else 0,
                        1 if data.get("open_powershell", False) else 0,
                        1 if data.get("open_editor", True) else 0,
                        1 if data.get("start_focus", False) else 0,
                        str(data.get("notes") or ""),
                        now,
                        now,
                    ),
                )
                c.commit()
                return next(x for x in self.list_workspaces() if x["id"] == cur.lastrowid)
            finally:
                c.close()

    def mark_workspace_launched(self, workspace_id: int) -> None:
        with self.db._lock:
            c = self._conn()
            try:
                c.execute("UPDATE workspaces SET last_launched_at = ? WHERE id = ?", (utc_now_iso(), workspace_id))
                c.commit()
            finally:
                c.close()

    def delete_workspace(self, workspace_id: int) -> bool:
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute("DELETE FROM workspaces WHERE id = ?", (workspace_id,))
                c.commit()
                return cur.rowcount > 0
            finally:
                c.close()

    # ── Kanban board_status update ───────────────────────────────────────────

    def update_task_board_status(self, task_id: int, board_status: str) -> dict[str, Any] | None:
        if board_status not in VALID_BOARD_STATUSES:
            return None
        now = utc_now_iso()
        new_status = "completed" if board_status == "completed" else "pending"
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute(
                    "UPDATE tasks SET board_status = ?, status = ?, completed_at = ?, updated_at = ? WHERE id = ?",
                    (board_status, new_status, now if new_status == "completed" else None, now, task_id),
                )
                c.commit()
                if cur.rowcount == 0:
                    return None
                row = c.execute("SELECT project_id FROM tasks WHERE id = ?", (task_id,)).fetchone()
                if not row:
                    return None
                return next((t for t in self.db.list_tasks(project_id=row["project_id"]) if t["id"] == task_id), None)
            finally:
                c.close()
