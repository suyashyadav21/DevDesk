"""Unified Developer Activity Timeline aggregator (DevDesk v3.5.0).

Aggregates actual stored timestamps across Git commits, completed tasks,
focus sessions, AI handoffs/workflows, journal entries, knowledge entries,
and portfolio drafts — deduplicated by source + ID.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from .ai_center import AICenterRepository
from .db import Database
from .db_v3 import V3Repository
from .studio import StudioRepository


def _local_date(iso: str | None) -> str:
    if not iso:
        return ""
    try:
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is not None:
            return dt.astimezone().date().isoformat()
        return dt.date().isoformat()
    except ValueError:
        return iso[:10]


def aggregate_activity(
    *,
    db: Database,
    v3: V3Repository,
    ai_center: AICenterRepository,
    studio: StudioRepository,
    git_map: dict[str, dict[str, Any]],
    days: int = 30,
    project_id: int | None = None,
    event_type: str | None = None,
    query: str | None = None,
    limit: int = 120,
) -> dict[str, Any]:
    today = datetime.now().astimezone().date()
    cutoff_date = (today - timedelta(days=max(0, days - 1))).isoformat() if days > 0 else "0000-01-01"
    events: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    def push(key: str, kind: str, title: str, ts: str, pid: int | None, pname: str, sub: str = "", href: str = "#/overview") -> None:
        if not ts or key in seen_keys:
            return
        day = _local_date(ts)
        if day < cutoff_date:
            return
        if project_id is not None and pid != project_id:
            return
        if event_type and event_type != "all" and kind != event_type:
            return
        if query and query.strip().lower() not in f"{title} {pname} {sub} {kind}".lower():
            return
        seen_keys.add(key)
        events.append({"id": key, "kind": kind, "title": title, "timestamp": ts, "date": day, "project_id": pid, "project_name": pname, "sub": sub, "href": href})

    projects = db.list_projects()
    for p in projects:
        g = git_map.get(p["path"]) or {}
        for c in (g.get("recent_commits") or [])[:25]:
            push(f"commit:{p['id']}:{c.get('hash')}", "commit", c.get("subject", "Commit"), c.get("date", ""), p["id"], p["name"], c.get("short_hash", ""), f"#/project/{p['id']}")

    for t in db.list_tasks():
        if t.get("completed_at"):
            push(f"task:{t['id']}", "task", t["title"], t["completed_at"], t["project_id"], t.get("project_name", ""), "Completed task", f"#/project/{t['project_id']}")

    for s in db.list_sessions(limit=150):
        push(f"session:{s['id']}", "focus", s.get("objective") or "Focus session", s.get("started_at", ""), s.get("project_id"), s.get("project_name") or "General", f"{s.get('mode', 'focus')} · {int(s.get('elapsed_sec') or 0) // 60}m", "#/focus")

    linked_handoff_ids: set[int] = set()
    for w in ai_center.list_workflows():
        if w.get("handoff_id"):
            linked_handoff_ids.add(int(w["handoff_id"]))
        push(f"workflow:{w['id']}", "workflow", w["objective"], w.get("completed_at") or w.get("updated_at", ""), w.get("project_id"), w.get("project_name") or "", f"{w['agent_id']} · {w['status']}", "#/ai-workflows")

    for h in db.list_handoff_history(limit=80):
        if int(h["id"]) in linked_handoff_ids:
            continue
        push(f"handoff:{h['id']}", "handoff", f"{h.get('project_name') or 'Project'} · {h.get('handoff_type')}", h.get("created_at", ""), h.get("project_id"), h.get("project_name") or "", h.get("agent_profile", ""), "#/ai-handoff")

    for j in v3.list_journal(limit=80):
        push(f"journal:{j['id']}", "journal", f"Journal · {j['entry_date']}", j.get("created_at", ""), j.get("project_id"), j.get("project_name") or "", (j.get("work_completed") or "")[:90], "#/journal")

    for k in v3.list_knowledge():
        push(f"kb:{k['id']}", "knowledge", k["title"], k.get("updated_at", ""), k.get("project_id"), k.get("project_name") or "", k.get("category", ""), "#/knowledge")

    for d in studio.list_drafts():
        push(f"draft:{d['id']}", "portfolio", d["title"], d.get("updated_at", ""), d.get("project_id"), d.get("project_name") or "", d.get("doc_type", ""), "#/portfolio")

    events.sort(key=lambda e: e["timestamp"], reverse=True)

    # Heatmap over requested window (capped at 90 days)
    hm_days = min(max(days, 7), 90)
    buckets = {(today - timedelta(days=i)).isoformat(): 0 for i in range(hm_days - 1, -1, -1)}
    for e in events:
        if e["date"] in buckets:
            buckets[e["date"]] += 1

    # Deterministic summary
    summary = {
        "total_events": len(events),
        "commits": sum(1 for e in events if e["kind"] == "commit"),
        "tasks_completed": sum(1 for e in events if e["kind"] == "task"),
        "focus_sessions": sum(1 for e in events if e["kind"] == "focus"),
        "workflows": sum(1 for e in events if e["kind"] == "workflow"),
        "journal_entries": sum(1 for e in events if e["kind"] == "journal"),
        "drafts": sum(1 for e in events if e["kind"] == "portfolio"),
        "active_days": sum(1 for v in buckets.values() if v > 0),
    }

    return {
        "events": events[: max(1, min(limit, 300))],
        "heatmap": [{"date": k, "count": v} for k, v in buckets.items()],
        "summary": summary,
        "days": days,
    }
