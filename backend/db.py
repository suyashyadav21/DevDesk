"""SQLite database layer with versioned migrations and parameterized queries."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .config import (
    DEFAULT_DB_PATH,
    DEFAULT_SETTINGS,
    EXAMPLE_COMMANDS,
    VALID_MILESTONE_STATUSES,
    VALID_PRIORITIES,
    VALID_PROJECT_STATUSES,
)
from .migrations import get_schema_version, run_migrations


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _parse_json_list(raw: str | None) -> list[Any]:
    if not raw:
        return []
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except json.JSONDecodeError:
        return []


def _parse_json_dict(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        val = json.loads(raw)
        return val if isinstance(val, dict) else {}
    except json.JSONDecodeError:
        return {}


class Database:
    """Thread-safe SQLite wrapper using parameterized queries and migrations."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.migrations_applied: list[int] = []
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    def _init_db(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                self.migrations_applied = run_migrations(conn)
                now = utc_now_iso()
                for key, value in DEFAULT_SETTINGS.items():
                    conn.execute(
                        "INSERT OR IGNORE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                        (key, json.dumps(value), now),
                    )
                row = conn.execute("SELECT COUNT(*) AS cnt FROM commands").fetchone()
                if row and row["cnt"] == 0:
                    for cmd in EXAMPLE_COMMANDS:
                        conn.execute(
                            """
                            INSERT INTO commands (name, command, description, category, project_id, favorite, is_example, created_at, updated_at)
                            VALUES (?, ?, ?, ?, NULL, ?, ?, ?, ?)
                            """,
                            (
                                cmd["name"],
                                cmd["command"],
                                cmd["description"],
                                cmd["category"],
                                cmd["favorite"],
                                cmd["is_example"],
                                now,
                                now,
                            ),
                        )
                conn.commit()
            finally:
                conn.close()

    def schema_version(self) -> int:
        with self._lock:
            conn = self._connect()
            try:
                return get_schema_version(conn)
            finally:
                conn.close()

    # ── Settings ─────────────────────────────────────────────────────────────

    def get_settings(self) -> dict[str, Any]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute("SELECT key, value FROM settings").fetchall()
                result = json.loads(json.dumps(DEFAULT_SETTINGS))
                for row in rows:
                    try:
                        parsed = json.loads(row["value"])
                    except json.JSONDecodeError:
                        parsed = row["value"]
                    if row["key"] == "dashboard_widgets" and isinstance(parsed, dict):
                        merged = dict(DEFAULT_SETTINGS["dashboard_widgets"])
                        merged.update({k: bool(v) for k, v in parsed.items() if k in merged})
                        result["dashboard_widgets"] = merged
                    else:
                        result[row["key"]] = parsed
                return result
            finally:
                conn.close()

    def update_settings(self, updates: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        with self._lock:
            conn = self._connect()
            try:
                for key, value in updates.items():
                    if key not in DEFAULT_SETTINGS:
                        continue
                    conn.execute(
                        """
                        INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)
                        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                        """,
                        (key, json.dumps(value), now),
                    )
                conn.commit()
            finally:
                conn.close()
        return self.get_settings()

    # ── Projects ─────────────────────────────────────────────────────────────

    def _row_to_project(self, row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        data["languages"] = _parse_json_list(data.pop("languages_json", "[]"))
        data["frameworks"] = _parse_json_list(data.pop("frameworks_json", "[]"))
        data["tags"] = _parse_json_list(data.pop("tags_json", "[]"))
        data["links"] = _parse_json_list(data.pop("links_json", "[]"))
        data["is_pinned"] = bool(data.get("is_pinned", 0))
        data["is_favorite"] = bool(data.get("is_favorite", 0))
        data["is_archived"] = bool(data.get("is_archived", 0))
        data.setdefault("status", "active")
        data.setdefault("priority", "medium")
        return data

    def list_projects(self, *, include_archived: bool = True) -> list[dict[str, Any]]:
        where = "" if include_archived else "WHERE p.is_archived = 0"
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    f"""
                    SELECT p.*,
                        (SELECT COUNT(*) FROM tasks t WHERE t.project_id = p.id AND t.status = 'pending') AS pending_tasks,
                        (SELECT COUNT(*) FROM tasks t WHERE t.project_id = p.id AND t.status = 'completed') AS completed_tasks,
                        (SELECT COUNT(*) FROM commands c WHERE c.project_id = p.id) AS command_count,
                        (SELECT COUNT(*) FROM milestones m WHERE m.project_id = p.id) AS milestone_count,
                        (SELECT COALESCE(SUM(s.accumulated_sec), 0) FROM work_sessions s WHERE s.project_id = p.id) AS focus_seconds
                    FROM projects p
                    {where}
                    ORDER BY p.is_archived ASC, p.is_pinned DESC, p.is_favorite DESC, p.name COLLATE NOCASE ASC
                    """
                ).fetchall()
                return [self._row_to_project(r) for r in rows]
            finally:
                conn.close()

    def get_project(self, project_id: int) -> dict[str, Any] | None:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    """
                    SELECT p.*,
                        (SELECT COUNT(*) FROM tasks t WHERE t.project_id = p.id AND t.status = 'pending') AS pending_tasks,
                        (SELECT COUNT(*) FROM tasks t WHERE t.project_id = p.id AND t.status = 'completed') AS completed_tasks,
                        (SELECT COUNT(*) FROM commands c WHERE c.project_id = p.id) AS command_count,
                        (SELECT COUNT(*) FROM milestones m WHERE m.project_id = p.id) AS milestone_count,
                        (SELECT COALESCE(SUM(s.accumulated_sec), 0) FROM work_sessions s WHERE s.project_id = p.id) AS focus_seconds
                    FROM projects p
                    WHERE p.id = ?
                    """,
                    (project_id,),
                ).fetchone()
                return self._row_to_project(row) if row else None
            finally:
                conn.close()

    def create_or_update_discovered_project(
        self,
        *,
        name: str,
        path: str,
        languages: list[str],
        frameworks: list[str],
        description: str = "",
    ) -> tuple[dict[str, Any], bool]:
        now = utc_now_iso()
        with self._lock:
            conn = self._connect()
            try:
                existing = conn.execute("SELECT id FROM projects WHERE LOWER(path) = LOWER(?)", (path,)).fetchone()
                if existing:
                    conn.execute(
                        "UPDATE projects SET languages_json = ?, frameworks_json = ?, updated_at = ? WHERE id = ?",
                        (json.dumps(languages), json.dumps(frameworks), now, existing["id"]),
                    )
                    conn.commit()
                    return self.get_project(existing["id"]), False  # type: ignore[return-value]
                cur = conn.execute(
                    """
                    INSERT INTO projects (name, path, description, languages_json, frameworks_json, discovered_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (name, path, description, json.dumps(languages), json.dumps(frameworks), now, now),
                )
                conn.commit()
                return self.get_project(cur.lastrowid), True  # type: ignore[return-value]
            finally:
                conn.close()

    def update_project(self, project_id: int, fields: dict[str, Any]) -> dict[str, Any] | None:
        allowed_text = {
            "name",
            "description",
            "category",
            "color",
            "next_step",
            "notes",
            "last_opened_at",
            "objective",
            "architecture_summary",
            "decisions",
            "known_bugs",
            "constraints",
            "verification_results",
        }
        updates: list[str] = []
        params: list[Any] = []
        for k, v in fields.items():
            if k in allowed_text and (isinstance(v, str) or v is None):
                updates.append(f"{k} = ?")
                params.append(v if v is not None else "")
            elif k in ("is_pinned", "is_favorite", "is_archived"):
                updates.append(f"{k} = ?")
                params.append(1 if v else 0)
            elif k == "status" and v in VALID_PROJECT_STATUSES:
                updates.append("status = ?")
                params.append(v)
                if v == "archived":
                    updates.append("is_archived = ?")
                    params.append(1)
                elif "is_archived" not in fields:
                    updates.append("is_archived = ?")
                    params.append(0)
            elif k == "priority" and v in VALID_PRIORITIES:
                updates.append("priority = ?")
                params.append(v)
            elif k in ("languages", "frameworks", "tags", "links"):
                col = f"{k}_json"
                if isinstance(v, str):
                    val_list = [x.strip() for x in v.split(",") if x.strip()]
                elif isinstance(v, list):
                    val_list = v
                else:
                    continue
                updates.append(f"{col} = ?")
                params.append(json.dumps(val_list))
        if not updates:
            return self.get_project(project_id)
        updates.append("updated_at = ?")
        params.append(utc_now_iso())
        params.append(project_id)
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(f"UPDATE projects SET {', '.join(updates)} WHERE id = ?", params)
                conn.commit()
                if cur.rowcount == 0:
                    return None
            finally:
                conn.close()
        return self.get_project(project_id)

    def delete_project(self, project_id: int) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
                conn.commit()
                return cur.rowcount > 0
            finally:
                conn.close()

    # ── Milestones ───────────────────────────────────────────────────────────

    def list_milestones(self, project_id: int | None = None) -> list[dict[str, Any]]:
        where = "WHERE m.project_id = ?" if project_id is not None else ""
        params = [project_id] if project_id is not None else []
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    f"""
                    SELECT m.*, p.name AS project_name,
                        (SELECT COUNT(*) FROM tasks t WHERE t.milestone_id = m.id) AS total_tasks,
                        (SELECT COUNT(*) FROM tasks t WHERE t.milestone_id = m.id AND t.status = 'completed') AS completed_tasks
                    FROM milestones m
                    JOIN projects p ON p.id = m.project_id
                    {where}
                    ORDER BY CASE m.status WHEN 'active' THEN 0 WHEN 'planned' THEN 1 ELSE 2 END,
                             COALESCE(m.target_date, '9999-12-31') ASC
                    """,
                    params,
                ).fetchall()
                out = []
                for r in rows:
                    item = dict(r)
                    total = int(item.get("total_tasks") or 0)
                    done = int(item.get("completed_tasks") or 0)
                    item["progress_pct"] = round((done / total) * 100) if total > 0 else 0
                    out.append(item)
                return out
            finally:
                conn.close()

    def create_milestone(
        self,
        *,
        project_id: int,
        title: str,
        description: str = "",
        target_date: str | None = None,
        status: str = "planned",
    ) -> dict[str, Any]:
        now = utc_now_iso()
        st = status if status in VALID_MILESTONE_STATUSES else "planned"
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    """
                    INSERT INTO milestones (project_id, title, description, target_date, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (project_id, title.strip(), description.strip(), target_date or None, st, now, now),
                )
                conn.commit()
                items = self.list_milestones(project_id=project_id)
                return next((m for m in items if m["id"] == cur.lastrowid), items[0])
            finally:
                conn.close()

    def update_milestone(self, milestone_id: int, fields: dict[str, Any]) -> dict[str, Any] | None:
        updates: list[str] = []
        params: list[Any] = []
        if "title" in fields and isinstance(fields["title"], str) and fields["title"].strip():
            updates.append("title = ?")
            params.append(fields["title"].strip())
        if "description" in fields and isinstance(fields["description"], str):
            updates.append("description = ?")
            params.append(fields["description"].strip())
        if "target_date" in fields:
            updates.append("target_date = ?")
            params.append(fields["target_date"] or None)
        if "status" in fields and fields["status"] in VALID_MILESTONE_STATUSES:
            updates.append("status = ?")
            params.append(fields["status"])
        if not updates:
            return None
        updates.append("updated_at = ?")
        params.append(utc_now_iso())
        params.append(milestone_id)
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(f"UPDATE milestones SET {', '.join(updates)} WHERE id = ?", params)
                conn.commit()
                if cur.rowcount == 0:
                    return None
                row = conn.execute("SELECT project_id FROM milestones WHERE id = ?", (milestone_id,)).fetchone()
                if not row:
                    return None
                items = self.list_milestones(project_id=row["project_id"])
                return next((m for m in items if m["id"] == milestone_id), None)
            finally:
                conn.close()

    def delete_milestone(self, milestone_id: int) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("UPDATE tasks SET milestone_id = NULL WHERE milestone_id = ?", (milestone_id,))
                cur = conn.execute("DELETE FROM milestones WHERE id = ?", (milestone_id,))
                conn.commit()
                return cur.rowcount > 0
            finally:
                conn.close()

    # ── Tasks ────────────────────────────────────────────────────────────────

    def list_tasks(
        self,
        *,
        project_id: int | None = None,
        status: str | None = None,
        priority: str | None = None,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if project_id is not None:
            clauses.append("t.project_id = ?")
            params.append(project_id)
        if status in ("pending", "completed"):
            clauses.append("t.status = ?")
            params.append(status)
        if priority in VALID_PRIORITIES:
            clauses.append("t.priority = ?")
            params.append(priority)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        today_str = datetime.now(timezone.utc).date().isoformat()
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    f"""
                    SELECT t.*, p.name AS project_name, m.title AS milestone_title
                    FROM tasks t
                    JOIN projects p ON p.id = t.project_id
                    LEFT JOIN milestones m ON m.id = t.milestone_id
                    {where}
                    ORDER BY
                        CASE t.status WHEN 'pending' THEN 0 ELSE 1 END,
                        CASE t.priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,
                        COALESCE(t.due_date, '9999-12-31') ASC,
                        t.updated_at DESC
                    """,
                    params,
                ).fetchall()
                result = []
                for r in rows:
                    item = dict(r)
                    due = item.get("due_date")
                    item["is_overdue"] = bool(due and item["status"] == "pending" and due < today_str)
                    result.append(item)
                return result
            finally:
                conn.close()

    def create_task(
        self,
        *,
        project_id: int,
        title: str,
        description: str = "",
        priority: str = "medium",
        due_date: str | None = None,
        milestone_id: int | None = None,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        prio = priority if priority in VALID_PRIORITIES else "medium"
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    """
                    INSERT INTO tasks (project_id, title, description, priority, status, due_date, milestone_id, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 'pending', ?, ?, ?, ?)
                    """,
                    (project_id, title.strip(), description.strip(), prio, due_date or None, milestone_id, now, now),
                )
                conn.commit()
                items = self.list_tasks(project_id=project_id)
                return next((t for t in items if t["id"] == cur.lastrowid), items[0])
            finally:
                conn.close()

    def update_task(self, task_id: int, fields: dict[str, Any]) -> dict[str, Any] | None:
        now = utc_now_iso()
        updates: list[str] = []
        params: list[Any] = []
        if "title" in fields and isinstance(fields["title"], str) and fields["title"].strip():
            updates.append("title = ?")
            params.append(fields["title"].strip())
        if "description" in fields and isinstance(fields["description"], str):
            updates.append("description = ?")
            params.append(fields["description"].strip())
        if "priority" in fields and fields["priority"] in VALID_PRIORITIES:
            updates.append("priority = ?")
            params.append(fields["priority"])
        if "due_date" in fields:
            updates.append("due_date = ?")
            params.append(fields["due_date"] or None)
        if "milestone_id" in fields:
            val = fields["milestone_id"]
            updates.append("milestone_id = ?")
            params.append(int(val) if val not in (None, "", 0, "0") else None)
        if "status" in fields and fields["status"] in ("pending", "completed"):
            updates.append("status = ?")
            params.append(fields["status"])
            updates.append("completed_at = ?")
            params.append(now if fields["status"] == "completed" else None)
        if not updates:
            return None
        updates.append("updated_at = ?")
        params.append(now)
        params.append(task_id)
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(f"UPDATE tasks SET {', '.join(updates)} WHERE id = ?", params)
                conn.commit()
                if cur.rowcount == 0:
                    return None
                row = conn.execute("SELECT project_id FROM tasks WHERE id = ?", (task_id,)).fetchone()
                if not row:
                    return None
                items = self.list_tasks(project_id=row["project_id"])
                return next((t for t in items if t["id"] == task_id), None)
            finally:
                conn.close()

    def delete_task(self, task_id: int) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
                conn.commit()
                return cur.rowcount > 0
            finally:
                conn.close()

    # ── Commands ─────────────────────────────────────────────────────────────

    def list_commands(
        self,
        *,
        project_id: int | None = None,
        category: str | None = None,
        favorite: bool | None = None,
        query: str | None = None,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if project_id is not None:
            clauses.append("c.project_id = ?")
            params.append(project_id)
        if category:
            clauses.append("LOWER(c.category) = LOWER(?)")
            params.append(category)
        if favorite is True:
            clauses.append("c.favorite = 1")
        if query:
            like = f"%{query.strip()}%"
            clauses.append("(c.name LIKE ? OR c.command LIKE ? OR c.description LIKE ? OR c.category LIKE ?)")
            params.extend([like, like, like, like])
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    f"""
                    SELECT c.*, p.name AS project_name
                    FROM commands c
                    LEFT JOIN projects p ON p.id = c.project_id
                    {where}
                    ORDER BY c.favorite DESC, c.is_example ASC, c.name COLLATE NOCASE ASC
                    """,
                    params,
                ).fetchall()
                result = []
                for r in rows:
                    item = dict(r)
                    item["favorite"] = bool(item.get("favorite", 0))
                    item["is_example"] = bool(item.get("is_example", 0))
                    result.append(item)
                return result
            finally:
                conn.close()

    def create_command(
        self,
        *,
        name: str,
        command: str,
        description: str = "",
        category: str = "General",
        project_id: int | None = None,
        favorite: bool = False,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    """
                    INSERT INTO commands (name, command, description, category, project_id, favorite, is_example, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)
                    """,
                    (name.strip(), command.strip(), description.strip(), category.strip() or "General", project_id, 1 if favorite else 0, now, now),
                )
                conn.commit()
                row = conn.execute(
                    "SELECT c.*, p.name AS project_name FROM commands c LEFT JOIN projects p ON p.id = c.project_id WHERE c.id = ?",
                    (cur.lastrowid,),
                ).fetchone()
                item = dict(row)
                item["favorite"] = bool(item.get("favorite", 0))
                item["is_example"] = bool(item.get("is_example", 0))
                return item
            finally:
                conn.close()

    def update_command(self, command_id: int, fields: dict[str, Any]) -> dict[str, Any] | None:
        updates: list[str] = []
        params: list[Any] = []
        if "name" in fields and isinstance(fields["name"], str) and fields["name"].strip():
            updates.append("name = ?")
            params.append(fields["name"].strip())
        if "command" in fields and isinstance(fields["command"], str) and fields["command"].strip():
            updates.append("command = ?")
            params.append(fields["command"].strip())
        if "description" in fields and isinstance(fields["description"], str):
            updates.append("description = ?")
            params.append(fields["description"].strip())
        if "category" in fields and isinstance(fields["category"], str):
            updates.append("category = ?")
            params.append(fields["category"].strip() or "General")
        if "project_id" in fields:
            val = fields["project_id"]
            updates.append("project_id = ?")
            params.append(int(val) if val not in (None, "", 0, "0") else None)
        if "favorite" in fields:
            updates.append("favorite = ?")
            params.append(1 if fields["favorite"] else 0)
        if not updates:
            return None
        updates.append("updated_at = ?")
        params.append(utc_now_iso())
        params.append(command_id)
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(f"UPDATE commands SET {', '.join(updates)} WHERE id = ?", params)
                conn.commit()
                if cur.rowcount == 0:
                    return None
                row = conn.execute(
                    "SELECT c.*, p.name AS project_name FROM commands c LEFT JOIN projects p ON p.id = c.project_id WHERE c.id = ?",
                    (command_id,),
                ).fetchone()
                if not row:
                    return None
                item = dict(row)
                item["favorite"] = bool(item.get("favorite", 0))
                item["is_example"] = bool(item.get("is_example", 0))
                return item
            finally:
                conn.close()

    def delete_command(self, command_id: int) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute("DELETE FROM commands WHERE id = ?", (command_id,))
                conn.commit()
                return cur.rowcount > 0
            finally:
                conn.close()

    # ── Notes (Global & Project) ─────────────────────────────────────────────

    def list_notes(self, *, project_id: int | None = None, query: str | None = None) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if project_id is not None:
            clauses.append("n.project_id = ?")
            params.append(project_id)
        if query:
            like = f"%{query.strip()}%"
            clauses.append("(n.title LIKE ? OR n.content LIKE ? OR n.tags_json LIKE ?)")
            params.extend([like, like, like])
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    f"""
                    SELECT n.*, p.name AS project_name
                    FROM notes n
                    LEFT JOIN projects p ON p.id = n.project_id
                    {where}
                    ORDER BY n.is_pinned DESC, n.updated_at DESC
                    """,
                    params,
                ).fetchall()
                out = []
                for r in rows:
                    item = dict(r)
                    item["tags"] = _parse_json_list(item.pop("tags_json", "[]"))
                    item["is_pinned"] = bool(item.get("is_pinned", 0))
                    out.append(item)
                return out
            finally:
                conn.close()

    def create_note(
        self,
        *,
        title: str,
        content: str = "",
        project_id: int | None = None,
        tags: list[str] | str | None = None,
        is_pinned: bool = False,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        tag_list = [t.strip() for t in tags.split(",") if t.strip()] if isinstance(tags, str) else list(tags or [])
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    """
                    INSERT INTO notes (project_id, title, content, tags_json, is_pinned, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (project_id, title.strip(), content, json.dumps(tag_list), 1 if is_pinned else 0, now, now),
                )
                conn.commit()
                items = self.list_notes()
                return next((n for n in items if n["id"] == cur.lastrowid), items[0])
            finally:
                conn.close()

    def update_note(self, note_id: int, fields: dict[str, Any]) -> dict[str, Any] | None:
        updates: list[str] = []
        params: list[Any] = []
        if "title" in fields and isinstance(fields["title"], str) and fields["title"].strip():
            updates.append("title = ?")
            params.append(fields["title"].strip())
        if "content" in fields and isinstance(fields["content"], str):
            updates.append("content = ?")
            params.append(fields["content"])
        if "project_id" in fields:
            val = fields["project_id"]
            updates.append("project_id = ?")
            params.append(int(val) if val not in (None, "", 0, "0") else None)
        if "tags" in fields:
            raw = fields["tags"]
            tag_list = [t.strip() for t in raw.split(",") if t.strip()] if isinstance(raw, str) else list(raw or [])
            updates.append("tags_json = ?")
            params.append(json.dumps(tag_list))
        if "is_pinned" in fields:
            updates.append("is_pinned = ?")
            params.append(1 if fields["is_pinned"] else 0)
        if not updates:
            return None
        updates.append("updated_at = ?")
        params.append(utc_now_iso())
        params.append(note_id)
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(f"UPDATE notes SET {', '.join(updates)} WHERE id = ?", params)
                conn.commit()
                if cur.rowcount == 0:
                    return None
                items = self.list_notes()
                return next((n for n in items if n["id"] == note_id), None)
            finally:
                conn.close()

    def delete_note(self, note_id: int) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
                conn.commit()
                return cur.rowcount > 0
            finally:
                conn.close()

    # ── Work / Focus Sessions (timestamp-based) ──────────────────────────────

    def _compute_elapsed_sec(self, row: dict[str, Any]) -> int:
        acc = int(row.get("accumulated_sec") or 0)
        if row.get("status") == "running" and row.get("last_resumed_at"):
            try:
                resumed = datetime.fromisoformat(row["last_resumed_at"]).astimezone(timezone.utc)
                delta = int((datetime.now(timezone.utc) - resumed).total_seconds())
                return max(0, acc + delta)
            except ValueError:
                return acc
        return acc

    def list_sessions(self, *, project_id: int | None = None, limit: int = 50) -> list[dict[str, Any]]:
        where = "WHERE s.project_id = ?" if project_id is not None else ""
        params: list[Any] = [project_id] if project_id is not None else []
        params.append(max(1, min(limit, 200)))
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    f"""
                    SELECT s.*, p.name AS project_name
                    FROM work_sessions s
                    LEFT JOIN projects p ON p.id = s.project_id
                    {where}
                    ORDER BY s.started_at DESC
                    LIMIT ?
                    """,
                    params,
                ).fetchall()
                out = []
                for r in rows:
                    item = dict(r)
                    item["elapsed_sec"] = self._compute_elapsed_sec(item)
                    out.append(item)
                return out
            finally:
                conn.close()

    def get_active_session(self) -> dict[str, Any] | None:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    """
                    SELECT s.*, p.name AS project_name
                    FROM work_sessions s
                    LEFT JOIN projects p ON p.id = s.project_id
                    WHERE s.status IN ('running', 'paused')
                    ORDER BY s.started_at DESC LIMIT 1
                    """
                ).fetchone()
                if not row:
                    return None
                item = dict(row)
                item["elapsed_sec"] = self._compute_elapsed_sec(item)
                return item
            finally:
                conn.close()

    def start_session(
        self,
        *,
        project_id: int | None = None,
        objective: str = "",
        mode: str = "stopwatch",
        planned_duration_sec: int = 0,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        mode_clean = mode if mode in ("stopwatch", "focus", "break") else "stopwatch"
        with self._lock:
            # Finish any previously running/paused session cleanly
            active = self.get_active_session()
            if active:
                self.finish_session(active["id"])
            conn = self._connect()
            try:
                cur = conn.execute(
                    """
                    INSERT INTO work_sessions (project_id, objective, mode, status, planned_duration_sec, started_at, last_resumed_at, accumulated_sec, created_at, updated_at)
                    VALUES (?, ?, ?, 'running', ?, ?, ?, 0, ?, ?)
                    """,
                    (project_id, objective.strip(), mode_clean, max(0, int(planned_duration_sec or 0)), now, now, now, now),
                )
                conn.commit()
                return self.get_active_session()  # type: ignore[return-value]
            finally:
                conn.close()

    def pause_session(self, session_id: int) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute("SELECT * FROM work_sessions WHERE id = ?", (session_id,)).fetchone()
                if not row or row["status"] != "running":
                    return None
                elapsed = self._compute_elapsed_sec(dict(row))
                conn.execute(
                    "UPDATE work_sessions SET status = 'paused', accumulated_sec = ?, paused_at = ?, last_resumed_at = NULL, updated_at = ? WHERE id = ?",
                    (elapsed, now, now, session_id),
                )
                conn.commit()
                return self.get_active_session()
            finally:
                conn.close()

    def resume_session(self, session_id: int) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute("SELECT * FROM work_sessions WHERE id = ?", (session_id,)).fetchone()
                if not row or row["status"] != "paused":
                    return None
                conn.execute(
                    "UPDATE work_sessions SET status = 'running', last_resumed_at = ?, paused_at = NULL, updated_at = ? WHERE id = ?",
                    (now, now, session_id),
                )
                conn.commit()
                return self.get_active_session()
            finally:
                conn.close()

    def finish_session(self, session_id: int, *, notes: str | None = None) -> dict[str, Any] | None:
        now = utc_now_iso()
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute("SELECT * FROM work_sessions WHERE id = ?", (session_id,)).fetchone()
                if not row:
                    return None
                elapsed = self._compute_elapsed_sec(dict(row))
                final_notes = notes if notes is not None else row["notes"]
                conn.execute(
                    """
                    UPDATE work_sessions
                    SET status = 'completed', accumulated_sec = ?, ended_at = ?, last_resumed_at = NULL, notes = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (elapsed, now, final_notes, now, session_id),
                )
                conn.commit()
                items = self.list_sessions(limit=50)
                return next((s for s in items if s["id"] == session_id), None)
            finally:
                conn.close()

    def update_session(self, session_id: int, fields: dict[str, Any]) -> dict[str, Any] | None:
        updates: list[str] = []
        params: list[Any] = []
        if "objective" in fields and isinstance(fields["objective"], str):
            updates.append("objective = ?")
            params.append(fields["objective"].strip())
        if "notes" in fields and isinstance(fields["notes"], str):
            updates.append("notes = ?")
            params.append(fields["notes"])
        if "accumulated_sec" in fields:
            try:
                updates.append("accumulated_sec = ?")
                params.append(max(0, int(fields["accumulated_sec"])))
            except (TypeError, ValueError):
                pass
        if not updates:
            return None
        updates.append("updated_at = ?")
        params.append(utc_now_iso())
        params.append(session_id)
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(f"UPDATE work_sessions SET {', '.join(updates)} WHERE id = ?", params)
                conn.commit()
                if cur.rowcount == 0:
                    return None
                items = self.list_sessions(limit=50)
                return next((s for s in items if s["id"] == session_id), None)
            finally:
                conn.close()

    def delete_session(self, session_id: int) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute("DELETE FROM work_sessions WHERE id = ?", (session_id,))
                conn.commit()
                return cur.rowcount > 0
            finally:
                conn.close()

    def get_focus_totals(self) -> dict[str, Any]:
        sessions = self.list_sessions(limit=200)
        now = datetime.now(timezone.utc)
        today_str = now.date().isoformat()
        week_cutoff = (now - timedelta(days=7)).date().isoformat()
        today_sec = 0
        week_sec = 0
        by_project: dict[str, int] = {}

        for s in sessions:
            sec = int(s.get("elapsed_sec") or 0)
            day = (s.get("started_at") or "")[:10]
            if day == today_str:
                today_sec += sec
            if day >= week_cutoff:
                week_sec += sec
            pname = s.get("project_name") or "General"
            by_project[pname] = by_project.get(pname, 0) + sec

        return {
            "today_sec": today_sec,
            "week_sec": week_sec,
            "session_count": len(sessions),
            "by_project": [
                {"project": k, "seconds": v}
                for k, v in sorted(by_project.items(), key=lambda kv: kv[1], reverse=True)
            ],
        }

    # ── AI Handoff Templates & History ───────────────────────────────────────

    def list_handoff_templates(self) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute("SELECT * FROM handoff_templates ORDER BY updated_at DESC").fetchall()
                out = []
                for r in rows:
                    item = dict(r)
                    item["sections"] = _parse_json_dict(item.pop("sections_json", "{}"))
                    out.append(item)
                return out
            finally:
                conn.close()

    def create_handoff_template(self, data: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    """
                    INSERT INTO handoff_templates
                        (name, agent_profile, handoff_type, sections_json, extra_instructions, output_requirements, constraints, compression_mode, max_chars, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(data.get("name") or "Untitled Template").strip(),
                        str(data.get("agent_profile") or "generic"),
                        str(data.get("handoff_type") or "continue"),
                        json.dumps(data.get("sections") or {}),
                        str(data.get("extra_instructions") or ""),
                        str(data.get("output_requirements") or ""),
                        str(data.get("constraints") or ""),
                        str(data.get("compression_mode") or "standard"),
                        int(data.get("max_chars") or 12000),
                        now,
                        now,
                    ),
                )
                conn.commit()
                items = self.list_handoff_templates()
                return next((t for t in items if t["id"] == cur.lastrowid), items[0])
            finally:
                conn.close()

    def delete_handoff_template(self, template_id: int) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute("DELETE FROM handoff_templates WHERE id = ?", (template_id,))
                conn.commit()
                return cur.rowcount > 0
            finally:
                conn.close()

    def list_handoff_history(self, *, project_id: int | None = None, limit: int = 40) -> list[dict[str, Any]]:
        where = "WHERE project_id = ?" if project_id is not None else ""
        params: list[Any] = [project_id] if project_id is not None else []
        params.append(max(1, min(limit, 100)))
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    f"SELECT * FROM handoff_history {where} ORDER BY created_at DESC LIMIT ?",
                    params,
                ).fetchall()
                return [dict(r) for r in rows]
            finally:
                conn.close()

    def create_handoff_history(self, data: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    """
                    INSERT INTO handoff_history
                        (project_id, project_name, agent_profile, handoff_type, compression_mode, prompt_markdown, char_count, approx_tokens, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        data.get("project_id"),
                        str(data.get("project_name") or ""),
                        str(data.get("agent_profile") or "generic"),
                        str(data.get("handoff_type") or "continue"),
                        str(data.get("compression_mode") or "standard"),
                        str(data.get("prompt_markdown") or ""),
                        int(data.get("char_count") or 0),
                        int(data.get("approx_tokens") or 0),
                        now,
                        now,
                    ),
                )
                conn.commit()
                row = conn.execute("SELECT * FROM handoff_history WHERE id = ?", (cur.lastrowid,)).fetchone()
                return dict(row)
            finally:
                conn.close()

    def update_handoff_report(self, history_id: int, fields: dict[str, Any]) -> dict[str, Any] | None:
        allowed = (
            "agent_report",
            "completed_tasks_note",
            "new_issues_note",
            "test_results_note",
            "files_changed_note",
            "next_steps_note",
        )
        updates: list[str] = []
        params: list[Any] = []
        for k in allowed:
            if k in fields and isinstance(fields[k], str):
                updates.append(f"{k} = ?")
                params.append(fields[k])
        if not updates:
            return None
        updates.append("updated_at = ?")
        params.append(utc_now_iso())
        params.append(history_id)
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(f"UPDATE handoff_history SET {', '.join(updates)} WHERE id = ?", params)
                conn.commit()
                if cur.rowcount == 0:
                    return None
                row = conn.execute("SELECT * FROM handoff_history WHERE id = ?", (history_id,)).fetchone()
                return dict(row) if row else None
            finally:
                conn.close()

    def delete_handoff_history(self, history_id: int) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute("DELETE FROM handoff_history WHERE id = ?", (history_id,))
                conn.commit()
                return cur.rowcount > 0
            finally:
                conn.close()

    # ── Portfolio Profiles ───────────────────────────────────────────────────

    def get_portfolio_profile(self, project_id: int) -> dict[str, Any]:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute("SELECT * FROM portfolio_profiles WHERE project_id = ?", (project_id,)).fetchone()
                if not row:
                    return {
                        "project_id": project_id,
                        "objective": "",
                        "technologies": "",
                        "contribution": "",
                        "challenges": "",
                        "results": "",
                        "outcomes": "",
                        "has_screenshots": False,
                        "has_install_docs": False,
                        "has_usage_docs": False,
                    }
                item = dict(row)
                item["has_screenshots"] = bool(item.get("has_screenshots"))
                item["has_install_docs"] = bool(item.get("has_install_docs"))
                item["has_usage_docs"] = bool(item.get("has_usage_docs"))
                return item
            finally:
                conn.close()

    def save_portfolio_profile(self, project_id: int, fields: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        cur = self.get_portfolio_profile(project_id)
        for k in ("objective", "technologies", "contribution", "challenges", "results", "outcomes"):
            if k in fields and isinstance(fields[k], str):
                cur[k] = fields[k]
        for k in ("has_screenshots", "has_install_docs", "has_usage_docs"):
            if k in fields:
                cur[k] = bool(fields[k])
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO portfolio_profiles
                        (project_id, objective, technologies, contribution, challenges, results, outcomes, has_screenshots, has_install_docs, has_usage_docs, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(project_id) DO UPDATE SET
                        objective = excluded.objective,
                        technologies = excluded.technologies,
                        contribution = excluded.contribution,
                        challenges = excluded.challenges,
                        results = excluded.results,
                        outcomes = excluded.outcomes,
                        has_screenshots = excluded.has_screenshots,
                        has_install_docs = excluded.has_install_docs,
                        has_usage_docs = excluded.has_usage_docs,
                        updated_at = excluded.updated_at
                    """,
                    (
                        project_id,
                        cur["objective"],
                        cur["technologies"],
                        cur["contribution"],
                        cur["challenges"],
                        cur["results"],
                        cur["outcomes"],
                        1 if cur["has_screenshots"] else 0,
                        1 if cur["has_install_docs"] else 0,
                        1 if cur["has_usage_docs"] else 0,
                        now,
                    ),
                )
                conn.commit()
            finally:
                conn.close()
        return self.get_portfolio_profile(project_id)

    # ── Storage Scan Persistence ─────────────────────────────────────────────

    def replace_storage_scans(self, items: list[dict[str, Any]]) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("DELETE FROM storage_scans")
                for it in items:
                    conn.execute(
                        """
                        INSERT INTO storage_scans (project_id, project_name, artifact_path, artifact_name, category, size_bytes, modified_at, scanned_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            it.get("project_id"),
                            it.get("project_name", ""),
                            it.get("artifact_path", ""),
                            it.get("artifact_name", ""),
                            it.get("category", ""),
                            int(it.get("size_bytes") or 0),
                            it.get("modified_at"),
                            it.get("scanned_at") or utc_now_iso(),
                        ),
                    )
                conn.commit()
            finally:
                conn.close()

    def list_storage_scans(self) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute("SELECT * FROM storage_scans ORDER BY size_bytes DESC").fetchall()
                return [dict(r) for r in rows]
            finally:
                conn.close()

    # ── Local Notifications ──────────────────────────────────────────────────

    def add_notification(self, title: str, message: str = "", level: str = "info") -> dict[str, Any]:
        now = utc_now_iso()
        lvl = level if level in ("info", "success", "warning", "error") else "info"
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    "INSERT INTO app_notifications (level, title, message, is_read, created_at) VALUES (?, ?, ?, 0, ?)",
                    (lvl, title[:160], message[:400], now),
                )
                # Keep notification list bounded
                conn.execute(
                    "DELETE FROM app_notifications WHERE id NOT IN (SELECT id FROM app_notifications ORDER BY id DESC LIMIT 40)"
                )
                conn.commit()
                row = conn.execute("SELECT * FROM app_notifications WHERE id = ?", (cur.lastrowid,)).fetchone()
                item = dict(row)
                item["is_read"] = bool(item["is_read"])
                return item
            finally:
                conn.close()

    def list_notifications(self) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute("SELECT * FROM app_notifications ORDER BY id DESC LIMIT 25").fetchall()
                out = []
                for r in rows:
                    item = dict(r)
                    item["is_read"] = bool(item["is_read"])
                    out.append(item)
                return out
            finally:
                conn.close()

    def mark_notifications_read(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("UPDATE app_notifications SET is_read = 1")
                conn.commit()
            finally:
                conn.close()

    # ── Universal Workspace Search ───────────────────────────────────────────

    def universal_search(self, query: str, limit: int = 30) -> list[dict[str, Any]]:
        q = (query or "").strip()
        if not q:
            return []
        like = f"%{q}%"
        results: list[dict[str, Any]] = []
        with self._lock:
            conn = self._connect()
            try:
                for r in conn.execute(
                    "SELECT id, name, description, path, tags_json FROM projects WHERE name LIKE ? OR description LIKE ? OR tags_json LIKE ? LIMIT 8",
                    (like, like, like),
                ):
                    results.append({"kind": "project", "id": r["id"], "title": r["name"], "sub": r["description"] or r["path"], "href": f"#/project/{r['id']}"})
                for r in conn.execute(
                    "SELECT id, title, content, project_id FROM notes WHERE title LIKE ? OR content LIKE ? OR tags_json LIKE ? LIMIT 6",
                    (like, like, like),
                ):
                    results.append({"kind": "note", "id": r["id"], "title": r["title"], "sub": (r["content"] or "")[:80], "href": "#/notes-tasks"})
                for r in conn.execute(
                    "SELECT id, title, project_id, priority FROM tasks WHERE title LIKE ? OR description LIKE ? LIMIT 6",
                    (like, like),
                ):
                    results.append({"kind": "task", "id": r["id"], "title": r["title"], "sub": f"Priority: {r['priority']}", "href": f"#/project/{r['project_id']}"})
                for r in conn.execute(
                    "SELECT id, name, command, category FROM commands WHERE name LIKE ? OR command LIKE ? OR description LIKE ? LIMIT 6",
                    (like, like, like),
                ):
                    results.append({"kind": "command", "id": r["id"], "title": r["name"], "sub": r["command"], "copy": r["command"]})
                for r in conn.execute(
                    "SELECT id, title, project_id, status FROM milestones WHERE title LIKE ? OR description LIKE ? LIMIT 5",
                    (like, like),
                ):
                    results.append({"kind": "milestone", "id": r["id"], "title": r["title"], "sub": f"Milestone · {r['status']}", "href": f"#/project/{r['project_id']}"})
                for r in conn.execute(
                    "SELECT id, project_name, handoff_type, agent_profile FROM handoff_history WHERE project_name LIKE ? OR prompt_markdown LIKE ? OR agent_report LIKE ? LIMIT 5",
                    (like, like, like),
                ):
                    results.append({"kind": "handoff", "id": r["id"], "title": f"{r['project_name']} · {r['handoff_type']}", "sub": f"Agent: {r['agent_profile']}", "href": "#/ai-handoff"})
                # v3.0+ tables
                for r in conn.execute(
                    "SELECT id, display_name, provider, model FROM agent_profiles WHERE display_name LIKE ? OR provider LIKE ? OR description LIKE ? LIMIT 5",
                    (like, like, like),
                ):
                    results.append({"kind": "agent", "id": r["id"], "title": r["display_name"], "sub": f"AI Agent · {r['provider']} {r['model']}".strip(), "href": "#/ai-agents"})
                for r in conn.execute(
                    "SELECT id, objective, agent_id, status FROM agent_tasks WHERE objective LIKE ? OR report LIKE ? LIMIT 5",
                    (like, like),
                ):
                    results.append({"kind": "agent_task", "id": r["id"], "title": r["objective"], "sub": f"{r['agent_id']} · {r['status']}", "href": "#/ai-agents"})
                for r in conn.execute(
                    "SELECT id, service_name, plan_name, usage_percent FROM ai_quotas WHERE service_name LIKE ? OR plan_name LIKE ? LIMIT 4",
                    (like, like),
                ):
                    results.append({"kind": "quota", "id": r["id"], "title": r["service_name"], "sub": f"{r['plan_name'] or 'Quota'} · {r['usage_percent']}% used", "href": "#/ai-quotas"})
                for r in conn.execute(
                    "SELECT id, title, category FROM knowledge_entries WHERE title LIKE ? OR content LIKE ? OR tags_json LIKE ? LIMIT 6",
                    (like, like, like),
                ):
                    results.append({"kind": "knowledge", "id": r["id"], "title": r["title"], "sub": f"KB · {r['category']}", "href": "#/knowledge"})
                for r in conn.execute(
                    "SELECT id, title, language, code FROM snippets WHERE title LIKE ? OR description LIKE ? OR code LIKE ? OR tags_json LIKE ? LIMIT 6",
                    (like, like, like, like),
                ):
                    results.append({"kind": "snippet", "id": r["id"], "title": r["title"], "sub": f"Snippet · {r['language']}", "copy": r["code"]})
                for r in conn.execute(
                    "SELECT id, entry_date, work_completed FROM journal_entries WHERE work_completed LIKE ? OR lessons_learned LIKE ? OR tags_json LIKE ? LIMIT 5",
                    (like, like, like),
                ):
                    results.append({"kind": "journal", "id": r["id"], "title": f"Journal · {r['entry_date']}", "sub": (r["work_completed"] or "")[:80], "href": "#/journal"})
                for r in conn.execute(
                    "SELECT id, name FROM workspaces WHERE name LIKE ? LIMIT 4",
                    (like,),
                ):
                    results.append({"kind": "workspace", "id": r["id"], "title": r["name"], "sub": "Workspace profile", "href": "#/launcher"})
                for r in conn.execute(
                    "SELECT id, objective, agent_id, status FROM ai_workflows WHERE objective LIKE ? OR completion_report LIKE ? LIMIT 5",
                    (like, like),
                ):
                    results.append({"kind": "workflow", "id": r["id"], "title": r["objective"], "sub": f"Workflow · {r['agent_id']} · {r['status']}", "href": "#/ai-workflows"})
                for r in conn.execute(
                    "SELECT id, name, agent_id FROM ai_session_plans WHERE name LIKE ? OR notes LIKE ? LIMIT 4",
                    (like, like),
                ):
                    results.append({"kind": "plan", "id": r["id"], "title": r["name"], "sub": f"Session plan · {r['agent_id']}", "href": "#/ai-planner"})
                for r in conn.execute(
                    "SELECT id, title, doc_type FROM portfolio_drafts WHERE title LIKE ? OR content_markdown LIKE ? LIMIT 4",
                    (like, like),
                ):
                    results.append({"kind": "portfolio", "id": r["id"], "title": r["title"], "sub": f"Draft · {r['doc_type']}", "href": "#/portfolio"})
            finally:
                conn.close()
        return results[: max(1, min(limit, 50))]

    # ── Export & Safe Restore ────────────────────────────────────────────────

    def export_data(self) -> dict[str, Any]:
        with self._lock:
            c = self._connect()
            try:
                v3_dump = {}
                for tbl in (
                    "agent_profiles",
                    "agent_tasks",
                    "ai_quotas",
                    "ai_quota_snapshots",
                    "knowledge_entries",
                    "snippets",
                    "journal_entries",
                    "workspaces",
                    "ai_workflows",
                    "ai_session_plans",
                    "ai_plan_tasks",
                    "portfolio_drafts",
                ):
                    try:
                        v3_dump[tbl] = [dict(r) for r in c.execute(f"SELECT * FROM {tbl}").fetchall()]
                    except sqlite3.OperationalError:
                        v3_dump[tbl] = []
            finally:
                c.close()

        return {
            "app": "DevDesk",
            "exported_at": utc_now_iso(),
            "settings": self.get_settings(),
            "projects": self.list_projects(include_archived=True),
            "milestones": self.list_milestones(),
            "tasks": self.list_tasks(),
            "commands": self.list_commands(),
            "notes": self.list_notes(),
            "work_sessions": self.list_sessions(limit=200),
            "handoff_templates": self.list_handoff_templates(),
            "handoff_history": self.list_handoff_history(limit=100),
            **v3_dump,
        }

    def restore_from_json(self, payload: dict[str, Any]) -> dict[str, int]:
        """Restore validated JSON export inside a transaction (caller must back up DB first)."""
        now = utc_now_iso()
        counts = {"projects": 0, "tasks": 0, "commands": 0, "notes": 0, "milestones": 0}
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN")
                settings = payload.get("settings")
                if isinstance(settings, dict):
                    for k, v in settings.items():
                        if k in DEFAULT_SETTINGS:
                            conn.execute(
                                """
                                INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)
                                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                                """,
                                (k, json.dumps(v), now),
                            )

                id_map: dict[int, int] = {}
                for p in payload.get("projects", []):
                    if not isinstance(p, dict) or not p.get("path"):
                        continue
                    existing = conn.execute("SELECT id FROM projects WHERE LOWER(path) = LOWER(?)", (p["path"],)).fetchone()
                    if existing:
                        id_map[int(p.get("id", 0))] = int(existing["id"])
                        continue
                    cur = conn.execute(
                        """
                        INSERT INTO projects (name, path, description, languages_json, frameworks_json, tags_json, links_json, status, priority, is_pinned, is_favorite, is_archived, next_step, notes, objective, architecture_summary, decisions, known_bugs, constraints, verification_results, discovered_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(p.get("name") or "Project"),
                            str(p["path"]),
                            str(p.get("description") or ""),
                            json.dumps(p.get("languages") or []),
                            json.dumps(p.get("frameworks") or []),
                            json.dumps(p.get("tags") or []),
                            json.dumps(p.get("links") or []),
                            str(p.get("status") or "active"),
                            str(p.get("priority") or "medium"),
                            1 if p.get("is_pinned") else 0,
                            1 if p.get("is_favorite") else 0,
                            1 if p.get("is_archived") else 0,
                            str(p.get("next_step") or ""),
                            str(p.get("notes") or ""),
                            str(p.get("objective") or ""),
                            str(p.get("architecture_summary") or ""),
                            str(p.get("decisions") or ""),
                            str(p.get("known_bugs") or ""),
                            str(p.get("constraints") or ""),
                            str(p.get("verification_results") or ""),
                            str(p.get("discovered_at") or now),
                            str(p.get("updated_at") or now),
                        ),
                    )
                    id_map[int(p.get("id", 0))] = int(cur.lastrowid)
                    counts["projects"] += 1

                for c in payload.get("commands", []):
                    if not isinstance(c, dict) or not c.get("name") or not c.get("command"):
                        continue
                    dup = conn.execute(
                        "SELECT 1 FROM commands WHERE name = ? AND command = ?",
                        (c["name"], c["command"]),
                    ).fetchone()
                    if dup:
                        continue
                    pid = id_map.get(int(c["project_id"])) if c.get("project_id") else None
                    conn.execute(
                        """
                        INSERT INTO commands (name, command, description, category, project_id, favorite, is_example, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(c["name"]),
                            str(c["command"]),
                            str(c.get("description") or ""),
                            str(c.get("category") or "General"),
                            pid,
                            1 if c.get("favorite") else 0,
                            1 if c.get("is_example") else 0,
                            str(c.get("created_at") or now),
                            str(c.get("updated_at") or now),
                        ),
                    )
                    counts["commands"] += 1

                for t in payload.get("tasks", []):
                    if not isinstance(t, dict) or not t.get("title"):
                        continue
                    pid = id_map.get(int(t["project_id"])) if t.get("project_id") else None
                    if not pid:
                        continue
                    dup = conn.execute("SELECT 1 FROM tasks WHERE project_id = ? AND title = ?", (pid, t["title"])).fetchone()
                    if dup:
                        continue
                    conn.execute(
                        """
                        INSERT INTO tasks (project_id, title, description, priority, status, due_date, created_at, updated_at, completed_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            pid,
                            str(t["title"]),
                            str(t.get("description") or ""),
                            str(t.get("priority") or "medium"),
                            str(t.get("status") or "pending"),
                            t.get("due_date") or None,
                            str(t.get("created_at") or now),
                            str(t.get("updated_at") or now),
                            t.get("completed_at"),
                        ),
                    )
                    counts["tasks"] += 1

                for n in payload.get("notes", []):
                    if not isinstance(n, dict) or not n.get("title"):
                        continue
                    pid = id_map.get(int(n["project_id"])) if n.get("project_id") else None
                    dup = conn.execute("SELECT 1 FROM notes WHERE title = ? AND content = ?", (n["title"], n.get("content") or "")).fetchone()
                    if dup:
                        continue
                    conn.execute(
                        """
                        INSERT INTO notes (project_id, title, content, tags_json, is_pinned, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            pid,
                            str(n["title"]),
                            str(n.get("content") or ""),
                            json.dumps(n.get("tags") or []),
                            1 if n.get("is_pinned") else 0,
                            str(n.get("created_at") or now),
                            str(n.get("updated_at") or now),
                        ),
                    )
                    counts["notes"] += 1

                conn.commit()
                return counts
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()
