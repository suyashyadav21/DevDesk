"""Portfolio Studio Pro — 12 deterministic offline templates & draft persistence.

Never invents metrics, test results, user counts, or achievements.
"""

from __future__ import annotations

from typing import Any

from .db import Database, utc_now_iso

DOC_TYPES = [
    {"id": "github_readme", "label": "GitHub README"},
    {"id": "repo_description", "label": "GitHub Repository Description"},
    {"id": "release_notes", "label": "GitHub Release Notes"},
    {"id": "linkedin_announcement", "label": "LinkedIn Project Announcement"},
    {"id": "linkedin_progress", "label": "LinkedIn Progress Update"},
    {"id": "resume_description", "label": "Resume Project Description"},
    {"id": "resume_bullets", "label": "Resume Achievement Bullets"},
    {"id": "case_study", "label": "Technical Case Study"},
    {"id": "architecture_overview", "label": "Architecture Overview"},
    {"id": "demo_script", "label": "Demonstration Script"},
    {"id": "weekly_report", "label": "Weekly Development Report"},
    {"id": "handover_doc", "label": "Project Handover Document"},
]


def generate_studio_document(
    *,
    doc_type: str,
    project: dict[str, Any],
    profile: dict[str, Any],
    intel: dict[str, Any],
    completed_tasks: list[dict[str, Any]] | None = None,
    recent_commits: list[dict[str, Any]] | None = None,
) -> str:
    name = project.get("name", "Project")
    objective = (profile.get("objective") or project.get("objective") or project.get("description") or "[Add project objective]").strip()
    langs = intel.get("languages") or project.get("languages") or []
    fws = intel.get("frameworks") or project.get("frameworks") or []
    detected_stack = ", ".join(langs + fws)
    tech = (profile.get("technologies") or detected_stack or "[Specify technologies]").strip()
    contribution = (profile.get("contribution") or "[Enter verified personal contribution]").strip()
    challenges = (profile.get("challenges") or "[Enter challenges solved]").strip()
    results = (profile.get("results") or "[Enter user-verified results only]").strip()
    outcomes = (profile.get("outcomes") or "[Enter verified outcomes]").strip()
    done_lines = "\n".join(f"- {t['title']}" for t in (completed_tasks or [])[:8]) or "- [No completed tasks recorded]"
    commit_lines = "\n".join(f"- `{c.get('short_hash')}` {c.get('subject')}" for c in (recent_commits or [])[:8]) or "- [No recent local commits]"

    templates = {
        "github_readme": f"# {name}\n\n{objective}\n\n## Technology Stack (Detected / Specified)\n- {tech}\n\n## Installation & Usage\n1. [Add setup command]\n2. [Add launch command]\n\n## Testing\n- [Specify verified test command and results]\n\n## License\n- [Confirm license]",
        "repo_description": f"{name} — {objective}"[:160],
        "release_notes": f"## {name} — Release Notes\n\n### Completed Work\n{done_lines}\n\n### Recent Commits\n{commit_lines}\n\n### Verification\n- {results}",
        "linkedin_announcement": f"I built {name} using {tech}.\n\nObjective: {objective}\nContribution: {contribution}\nChallenge: {challenges}\nVerified outcome: {outcomes}\n\n#SoftwareEngineering #DeveloperTools",
        "linkedin_progress": f"Progress update on {name}:\n\nCompleted recently:\n{done_lines}\n\nNext focus:\n- {project.get('next_step') or '[Add next step]'}",
        "resume_description": f"**{name}** ({tech}) — {objective}. {contribution}",
        "resume_bullets": f"- Built {name} using {tech}: {objective}\n- Contribution: {contribution}\n- Resolved: {challenges}\n- Verified result: {results}",
        "case_study": f"# Case Study: {name}\n\n## Context & Objective\n{objective}\n\n## Technical Stack\n{tech}\n\n## Architecture & Decisions\n{project.get('architecture_summary') or '[Add architecture summary]'}\n\n## Challenges Solved\n{challenges}\n\n## Verified Results\n{results}\n\n## Outcomes\n{outcomes}",
        "architecture_overview": f"# {name} — Architecture Overview\n\n- **Stack:** {tech}\n- **Summary:** {project.get('architecture_summary') or '[Describe components and boundaries]'}\n- **Key Decisions:** {project.get('decisions') or '[Record architectural decisions]'}\n- **Constraints:** {project.get('constraints') or '[Record constraints]'}",
        "demo_script": f"# {name} — Demonstration Script\n\n1. **Opening (30s):** {objective}\n2. **Core Walkthrough:** Demonstrate primary workflow using {tech}.\n3. **Engineering Highlight:** Explain {challenges}\n4. **Verified Evidence:** {results}\n5. **Next Steps:** {project.get('next_step') or '[Add roadmap]'}",
        "weekly_report": f"# Weekly Report — {name}\n\n## Completed Tasks\n{done_lines}\n\n## Local Commits\n{commit_lines}\n\n## Next Steps\n- {project.get('next_step') or '[Add next step]'}",
        "handover_doc": f"# {name} — Handover Document\n\n## Objective\n{objective}\n\n## Stack\n{tech}\n\n## Known Issues\n{project.get('known_bugs') or '[None recorded]'}\n\n## Latest Verification\n{project.get('verification_results') or '[Unverified — run test suite]'}\n\n## Immediate Next Step\n{project.get('next_step') or '[Add next step]'}",
    }
    return templates.get(doc_type, templates["github_readme"])


class StudioRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def list_drafts(self, *, project_id: int | None = None, query: str | None = None) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if project_id is not None:
            clauses.append("d.project_id = ?")
            params.append(project_id)
        if query:
            like = f"%{query.strip()}%"
            clauses.append("(d.title LIKE ? OR d.content_markdown LIKE ? OR d.doc_type LIKE ?)")
            params.extend([like, like, like])
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.db._lock:
            c = self.db._connect()
            try:
                rows = c.execute(
                    f"""
                    SELECT d.*, p.name AS project_name
                    FROM portfolio_drafts d
                    LEFT JOIN projects p ON p.id = d.project_id
                    {where}
                    ORDER BY d.updated_at DESC
                    """,
                    params,
                ).fetchall()
                return [dict(r) for r in rows]
            finally:
                c.close()

    def create_draft(self, data: dict[str, Any]) -> dict[str, Any]:
        now = utc_now_iso()
        pid = int(data["project_id"]) if data.get("project_id") not in (None, "", 0, "0") else None
        with self.db._lock:
            c = self.db._connect()
            try:
                cur = c.execute(
                    "INSERT INTO portfolio_drafts (project_id, doc_type, title, content_markdown, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (pid, str(data.get("doc_type") or "github_readme"), str(data.get("title") or "Untitled Draft").strip(), str(data.get("content_markdown") or ""), now, now),
                )
                c.commit()
                return next(x for x in self.list_drafts() if x["id"] == cur.lastrowid)
            finally:
                c.close()

    def update_draft(self, draft_id: int, data: dict[str, Any]) -> dict[str, Any] | None:
        updates: list[str] = []
        params: list[Any] = []
        for k in ("title", "doc_type", "content_markdown"):
            if k in data and isinstance(data[k], str):
                updates.append(f"{k} = ?")
                params.append(data[k])
        if not updates:
            return None
        updates.append("updated_at = ?")
        params.append(utc_now_iso())
        params.append(draft_id)
        with self.db._lock:
            c = self.db._connect()
            try:
                cur = c.execute(f"UPDATE portfolio_drafts SET {', '.join(updates)} WHERE id = ?", params)
                c.commit()
                if cur.rowcount == 0:
                    return None
                return next((x for x in self.list_drafts() if x["id"] == draft_id), None)
            finally:
                c.close()

    def delete_draft(self, draft_id: int) -> bool:
        with self.db._lock:
            c = self.db._connect()
            try:
                cur = c.execute("DELETE FROM portfolio_drafts WHERE id = ?", (draft_id,))
                c.commit()
                return cur.rowcount > 0
            finally:
                c.close()
