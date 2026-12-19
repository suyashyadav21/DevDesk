"""DevDesk v3.3 Unified AI Productivity Center repository.

Connects AI Workflows (with linked Handoffs, Agent Tasks, and follow-up chains),
advanced manual Quota calculations, and the AI Development Session Planner.
Zero external AI calls — all data is local and user-controlled.
"""

from __future__ import annotations

from typing import Any

from .db import Database, utc_now_iso
from .db_v3 import V3Repository

VALID_WF_STATUSES = {
    "draft",
    "ready",
    "running",
    "awaiting_approval",
    "needs_review",
    "completed",
    "failed",
}


class AICenterRepository:
    """Parameterized repository for v3.3 AI Workflows & Session Planner."""

    def __init__(self, db: Database, v3: V3Repository) -> None:
        self.db = db
        self.v3 = v3

    def _conn(self):
        return self.db._connect()

    # ── Workflows ────────────────────────────────────────────────────────────

    def _enrich_wf(self, row: dict[str, Any]) -> dict[str, Any]:
        qb = row.get("quota_before")
        qa = row.get("quota_after")
        if qb is not None and qa is not None:
            row["estimated_consumption"] = round(float(qb) - float(qa), 2)
        else:
            row["estimated_consumption"] = None
        return row

    def list_workflows(self, *, status: str | None = None, project_id: int | None = None) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if status and status in VALID_WF_STATUSES:
            clauses.append("w.status = ?")
            params.append(status)
        if project_id is not None:
            clauses.append("w.project_id = ?")
            params.append(project_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.db._lock:
            c = self._conn()
            try:
                rows = c.execute(
                    f"""
                    SELECT w.*, p.name AS project_name
                    FROM ai_workflows w
                    LEFT JOIN projects p ON p.id = w.project_id
                    {where}
                    ORDER BY w.updated_at DESC
                    """,
                    params,
                ).fetchall()
                return [self._enrich_wf(dict(r)) for r in rows]
            finally:
                c.close()

    def get_workflow(self, wf_id: int) -> dict[str, Any] | None:
        items = self.list_workflows()
        return next((x for x in items if x["id"] == wf_id), None)

    def create_workflow(self, data: dict[str, Any]) -> dict[str, Any]:
        """Create a workflow and optionally auto-link a Handoff snapshot and Agent Task."""
        now = utc_now_iso()
        pid_raw = data.get("project_id")
        pid = int(pid_raw) if pid_raw not in (None, "", 0, "0") else None
        agent_id = str(data.get("agent_id") or "antigravity").strip()
        task_type = str(data.get("task_type") or "continue").strip()
        objective = str(data.get("objective") or "AI development workflow").strip()
        prompt = str(data.get("prompt_markdown") or "")
        status = str(data.get("status") or "ready")
        if status not in VALID_WF_STATUSES:
            status = "ready"
        parent_id = int(data["parent_workflow_id"]) if data.get("parent_workflow_id") not in (None, "", 0, "0") else None
        qb = float(data["quota_before"]) if data.get("quota_before") not in (None, "") else None
        qa = float(data["quota_after"]) if data.get("quota_after") not in (None, "") else None

        project_name = ""
        if pid is not None:
            proj = self.db.get_project(pid)
            project_name = proj["name"] if proj else ""

        handoff_id = None
        if data.get("create_handoff", True) and prompt:
            hh = self.db.create_handoff_history(
                {
                    "project_id": pid,
                    "project_name": project_name,
                    "agent_profile": agent_id,
                    "handoff_type": task_type,
                    "compression_mode": str(data.get("compression_mode") or "standard"),
                    "prompt_markdown": prompt,
                    "char_count": len(prompt),
                    "approx_tokens": max(1, round(len(prompt) / 4)) if prompt else 0,
                }
            )
            handoff_id = hh["id"]

        agent_task_id = None
        if data.get("create_agent_task", True):
            at_status = "planned" if status in ("draft", "ready") else (status if status in ("running", "awaiting_approval", "needs_review", "completed", "failed") else "planned")
            at = self.v3.create_agent_task(
                {
                    "agent_id": agent_id,
                    "project_id": pid,
                    "objective": objective,
                    "prompt_markdown": prompt,
                    "status": at_status,
                }
            )
            agent_task_id = at["id"]

        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute(
                    """
                    INSERT INTO ai_workflows
                        (project_id, agent_id, task_type, objective, prompt_markdown, status, handoff_id, agent_task_id, parent_workflow_id, quota_before, quota_after, completion_report, verified_results, issues, next_steps, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pid,
                        agent_id,
                        task_type,
                        objective,
                        prompt,
                        status,
                        handoff_id,
                        agent_task_id,
                        parent_id,
                        qb,
                        qa,
                        str(data.get("completion_report") or ""),
                        str(data.get("verified_results") or ""),
                        str(data.get("issues") or ""),
                        str(data.get("next_steps") or ""),
                        now,
                        now,
                    ),
                )
                c.commit()
                return self.get_workflow(int(cur.lastrowid))  # type: ignore[return-value]
            finally:
                c.close()

    def update_workflow(self, wf_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        now = utc_now_iso()
        cur_wf = self.get_workflow(wf_id)
        if not cur_wf:
            return None
        updates: list[str] = []
        params: list[Any] = []
        for k in ("objective", "prompt_markdown", "completion_report", "verified_results", "issues", "next_steps", "task_type", "agent_id"):
            if k in data and isinstance(data[k], str):
                updates.append(f"{k} = ?")
                params.append(data[k])
        for num_k in ("quota_before", "quota_after"):
            if num_k in data:
                val = data[num_k]
                updates.append(f"{num_k} = ?")
                params.append(float(val) if val not in (None, "") else None)
        if "status" in data and data["status"] in VALID_WF_STATUSES:
            st = data["status"]
            updates.append("status = ?")
            params.append(st)
            if st in ("completed", "failed"):
                updates.append("completed_at = ?")
                params.append(now)
            # Keep linked agent task in sync when explicitly updated
            if cur_wf.get("agent_task_id"):
                mapped = "planned" if st in ("draft", "ready") else st
                self.v3.update_agent_task(int(cur_wf["agent_task_id"]), {"status": mapped})
        if not updates:
            return cur_wf
        updates.append("updated_at = ?")
        params.append(now)
        params.append(wf_id)
        with self.db._lock:
            c = self._conn()
            try:
                c.execute(f"UPDATE ai_workflows SET {', '.join(updates)} WHERE id = ?", params)
                c.commit()
            finally:
                c.close()
        return self.get_workflow(wf_id)

    def delete_workflow(self, wf_id: int) -> bool:
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute("DELETE FROM ai_workflows WHERE id = ?", (wf_id,))
                c.commit()
                return cur.rowcount > 0
            finally:
                c.close()

    # ── AI Quota Analytics (strictly derived from manual snapshots) ──────────

    def enrich_quotas(self, quotas: list[dict[str, Any]]) -> list[dict[str, Any]]:
        enriched: list[dict[str, Any]] = []
        for q in quotas:
            item = dict(q)
            snaps = item.get("snapshots") or []
            deltas: list[float] = []
            for i in range(1, len(snaps)):
                prev_pct = float(snaps[i - 1].get("usage_percent") or 0)
                cur_pct = float(snaps[i].get("usage_percent") or 0)
                delta = round(cur_pct - prev_pct, 2)
                if delta > 0:
                    deltas.append(delta)
            avg_delta = round(sum(deltas) / len(deltas), 2) if deltas else None
            est_per_task = item.get("est_per_task")
            basis = float(est_per_task) if est_per_task and float(est_per_task) > 0 else avg_delta
            rem_pct = max(0.0, round(100.0 - float(item.get("usage_percent") or 0), 1))
            item["remaining_percent"] = rem_pct
            item["avg_snapshot_delta_pct"] = avg_delta
            item["est_remaining_tasks"] = int(rem_pct // basis) if basis and basis > 0 else None
            item["snapshot_deltas"] = deltas
            enriched.append(item)
        return enriched

    # ── AI Development Session Planner ───────────────────────────────────────

    def _compute_plan_metrics(self, plan: dict[str, Any], tasks: list[dict[str, Any]]) -> dict[str, Any]:
        rem_quota_budget = float(plan.get("remaining_quota") or 0)
        time_budget = int(plan.get("time_budget_min") or 0)
        est_total_quota = round(sum(float(t.get("est_quota") or 0) for t in tasks if t.get("status") != "completed"), 2)
        est_total_dur = sum(int(t.get("est_duration_min") or 0) for t in tasks if t.get("status") != "completed")
        completed_count = sum(1 for t in tasks if t.get("status") == "completed")
        actual_quota_used = round(sum(float(t.get("actual_quota") or 0) for t in tasks if t.get("actual_quota") is not None), 2)
        remaining_after_plan = round(rem_quota_budget - actual_quota_used - est_total_quota, 2)
        remaining_time = time_budget - est_total_dur
        warnings: list[str] = []
        if remaining_after_plan < 0:
            warnings.append(f"Planned quota exceeds budget by {abs(remaining_after_plan)} {plan.get('quota_unit', '%')}")
        if remaining_time < 0:
            warnings.append(f"Planned duration exceeds time budget by {abs(remaining_time)} min")
        plan["tasks"] = tasks
        plan["est_total_quota"] = est_total_quota
        plan["est_total_duration_min"] = est_total_dur
        plan["actual_quota_used"] = actual_quota_used
        plan["remaining_quota_after_plan"] = remaining_after_plan
        plan["remaining_time_min"] = remaining_time
        plan["completed_tasks"] = completed_count
        plan["total_tasks"] = len(tasks)
        plan["warnings"] = warnings
        return plan

    def list_plans(self) -> list[dict[str, Any]]:
        with self.db._lock:
            c = self._conn()
            try:
                plans = [
                    dict(r)
                    for r in c.execute(
                        """
                        SELECT s.*, p.name AS project_name
                        FROM ai_session_plans s
                        LEFT JOIN projects p ON p.id = s.project_id
                        ORDER BY s.updated_at DESC
                        """
                    ).fetchall()
                ]
                for plan in plans:
                    tasks = [
                        dict(t)
                        for t in c.execute(
                            "SELECT * FROM ai_plan_tasks WHERE plan_id = ? ORDER BY sort_order ASC, id ASC",
                            (plan["id"],),
                        ).fetchall()
                    ]
                    self._compute_plan_metrics(plan, tasks)
                return plans
            finally:
                c.close()

    def create_plan(self, data: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        pid = int(data["project_id"]) if data.get("project_id") not in (None, "", 0, "0") else None
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute(
                    """
                    INSERT INTO ai_session_plans (name, agent_id, project_id, remaining_quota, quota_unit, time_budget_min, notes, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(data.get("name") or "AI Session Plan").strip(),
                        str(data.get("agent_id") or "antigravity").strip(),
                        pid,
                        max(0.0, float(data.get("remaining_quota") or 100)),
                        str(data.get("quota_unit") or "%").strip()[:16],
                        max(5, int(data.get("time_budget_min") or 120)),
                        str(data.get("notes") or "").strip(),
                        now,
                        now,
                    ),
                )
                c.commit()
                return next(p for p in self.list_plans() if p["id"] == cur.lastrowid)
            finally:
                c.close()

    def delete_plan(self, plan_id: int) -> bool:
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute("DELETE FROM ai_session_plans WHERE id = ?", (plan_id,))
                c.commit()
                return cur.rowcount > 0
            finally:
                c.close()

    def add_plan_task(self, plan_id: int, data: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        with self.db._lock:
            c = self._conn()
            try:
                cnt = c.execute("SELECT COUNT(*) FROM ai_plan_tasks WHERE plan_id = ?", (plan_id,)).fetchone()[0]
                cur = c.execute(
                    """
                    INSERT INTO ai_plan_tasks (plan_id, title, priority, est_quota, est_duration_min, status, sort_order, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, 'planned', ?, ?, ?)
                    """,
                    (
                        plan_id,
                        str(data.get("title") or "Planned task").strip(),
                        str(data.get("priority") or "medium"),
                        max(0.0, float(data.get("est_quota") or 0)),
                        max(1, int(data.get("est_duration_min") or 15)),
                        int(cnt),
                        now,
                        now,
                    ),
                )
                c.execute("UPDATE ai_session_plans SET updated_at = ? WHERE id = ?", (now, plan_id))
                c.commit()
                row = c.execute("SELECT * FROM ai_plan_tasks WHERE id = ?", (cur.lastrowid,)).fetchone()
                return dict(row)
            finally:
                c.close()

    def update_plan_task(self, task_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        now = utc_now_iso()
        updates: list[str] = []
        params: list[Any] = []
        for k in ("title", "priority", "status"):
            if k in data and isinstance(data[k], str):
                updates.append(f"{k} = ?")
                params.append(data[k])
        for k in ("est_quota", "actual_quota"):
            if k in data:
                val = data[k]
                updates.append(f"{k} = ?")
                params.append(float(val) if val not in (None, "") else None)
        for k in ("est_duration_min", "actual_duration_min", "linked_workflow_id"):
            if k in data:
                val = data[k]
                updates.append(f"{k} = ?")
                params.append(int(val) if val not in (None, "") else None)
        if not updates:
            return None
        updates.append("updated_at = ?")
        params.append(now)
        params.append(task_id)
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute(f"UPDATE ai_plan_tasks SET {', '.join(updates)} WHERE id = ?", params)
                c.commit()
                if cur.rowcount == 0:
                    return None
                row = c.execute("SELECT * FROM ai_plan_tasks WHERE id = ?", (task_id,)).fetchone()
                return dict(row) if row else None
            finally:
                c.close()

    def delete_plan_task(self, task_id: int) -> bool:
        with self.db._lock:
            c = self._conn()
            try:
                cur = c.execute("DELETE FROM ai_plan_tasks WHERE id = ?", (task_id,))
                c.commit()
                return cur.rowcount > 0
            finally:
                c.close()
