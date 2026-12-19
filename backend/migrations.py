"""Versioned, transactional SQLite schema migrations for DevDesk."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _column_exists(conn: sqlite3.Connection, table: str, column: str) -> bool:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return any(r[1] == column for r in rows)


def _add_column_if_missing(conn: sqlite3.Connection, table: str, column: str, ddl: str) -> None:
    if not _column_exists(conn, table, column):
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def _migration_1(conn: sqlite3.Connection) -> None:
    """Baseline DevDesk v1.0.0 schema (idempotent for existing databases)."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            path TEXT NOT NULL UNIQUE,
            description TEXT NOT NULL DEFAULT '',
            languages_json TEXT NOT NULL DEFAULT '[]',
            frameworks_json TEXT NOT NULL DEFAULT '[]',
            is_pinned INTEGER NOT NULL DEFAULT 0,
            is_favorite INTEGER NOT NULL DEFAULT 0,
            next_step TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL DEFAULT '',
            last_opened_at TEXT,
            discovered_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            priority TEXT NOT NULL DEFAULT 'medium',
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            completed_at TEXT,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS commands (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            command TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT 'General',
            project_id INTEGER,
            favorite INTEGER NOT NULL DEFAULT 0,
            is_example INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
        );

        CREATE INDEX IF NOT EXISTS idx_tasks_project ON tasks(project_id);
        CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
        CREATE INDEX IF NOT EXISTS idx_commands_project ON commands(project_id);
        CREATE INDEX IF NOT EXISTS idx_commands_category ON commands(category);
        """
    )


def _migration_2(conn: sqlite3.Connection) -> None:
    """DevDesk v2.0.0 schema expansion preserving all v1 rows."""
    # Extended project intelligence & structured AI memory columns
    _add_column_if_missing(conn, "projects", "status", "TEXT NOT NULL DEFAULT 'active'")
    _add_column_if_missing(conn, "projects", "priority", "TEXT NOT NULL DEFAULT 'medium'")
    _add_column_if_missing(conn, "projects", "tags_json", "TEXT NOT NULL DEFAULT '[]'")
    _add_column_if_missing(conn, "projects", "category", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(conn, "projects", "color", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(conn, "projects", "links_json", "TEXT NOT NULL DEFAULT '[]'")
    _add_column_if_missing(conn, "projects", "is_archived", "INTEGER NOT NULL DEFAULT 0")
    _add_column_if_missing(conn, "projects", "objective", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(conn, "projects", "architecture_summary", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(conn, "projects", "decisions", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(conn, "projects", "known_bugs", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(conn, "projects", "constraints", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(conn, "projects", "verification_results", "TEXT NOT NULL DEFAULT ''")

    # Extended task columns
    _add_column_if_missing(conn, "tasks", "due_date", "TEXT")
    _add_column_if_missing(conn, "tasks", "milestone_id", "INTEGER")

    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS milestones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            target_date TEXT,
            status TEXT NOT NULL DEFAULT 'planned',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_milestones_project ON milestones(project_id);

        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER,
            title TEXT NOT NULL,
            content TEXT NOT NULL DEFAULT '',
            tags_json TEXT NOT NULL DEFAULT '[]',
            is_pinned INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_notes_project ON notes(project_id);

        CREATE TABLE IF NOT EXISTS work_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER,
            objective TEXT NOT NULL DEFAULT '',
            mode TEXT NOT NULL DEFAULT 'stopwatch',
            status TEXT NOT NULL DEFAULT 'running',
            planned_duration_sec INTEGER NOT NULL DEFAULT 0,
            started_at TEXT NOT NULL,
            last_resumed_at TEXT,
            paused_at TEXT,
            ended_at TEXT,
            accumulated_sec INTEGER NOT NULL DEFAULT 0,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_sessions_project ON work_sessions(project_id);
        CREATE INDEX IF NOT EXISTS idx_sessions_status ON work_sessions(status);

        CREATE TABLE IF NOT EXISTS handoff_templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            agent_profile TEXT NOT NULL DEFAULT 'generic',
            handoff_type TEXT NOT NULL DEFAULT 'continue',
            sections_json TEXT NOT NULL DEFAULT '{}',
            extra_instructions TEXT NOT NULL DEFAULT '',
            output_requirements TEXT NOT NULL DEFAULT '',
            constraints TEXT NOT NULL DEFAULT '',
            compression_mode TEXT NOT NULL DEFAULT 'standard',
            max_chars INTEGER NOT NULL DEFAULT 12000,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS handoff_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER,
            project_name TEXT NOT NULL DEFAULT '',
            agent_profile TEXT NOT NULL DEFAULT 'generic',
            handoff_type TEXT NOT NULL DEFAULT 'continue',
            compression_mode TEXT NOT NULL DEFAULT 'standard',
            prompt_markdown TEXT NOT NULL,
            char_count INTEGER NOT NULL DEFAULT 0,
            approx_tokens INTEGER NOT NULL DEFAULT 0,
            agent_report TEXT NOT NULL DEFAULT '',
            completed_tasks_note TEXT NOT NULL DEFAULT '',
            new_issues_note TEXT NOT NULL DEFAULT '',
            test_results_note TEXT NOT NULL DEFAULT '',
            files_changed_note TEXT NOT NULL DEFAULT '',
            next_steps_note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_handoff_project ON handoff_history(project_id);

        CREATE TABLE IF NOT EXISTS portfolio_profiles (
            project_id INTEGER PRIMARY KEY,
            objective TEXT NOT NULL DEFAULT '',
            technologies TEXT NOT NULL DEFAULT '',
            contribution TEXT NOT NULL DEFAULT '',
            challenges TEXT NOT NULL DEFAULT '',
            results TEXT NOT NULL DEFAULT '',
            outcomes TEXT NOT NULL DEFAULT '',
            has_screenshots INTEGER NOT NULL DEFAULT 0,
            has_install_docs INTEGER NOT NULL DEFAULT 0,
            has_usage_docs INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS storage_scans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER,
            project_name TEXT NOT NULL DEFAULT '',
            artifact_path TEXT NOT NULL,
            artifact_name TEXT NOT NULL,
            category TEXT NOT NULL,
            size_bytes INTEGER NOT NULL DEFAULT 0,
            modified_at TEXT,
            scanned_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_storage_project ON storage_scans(project_id);

        CREATE TABLE IF NOT EXISTS app_notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            level TEXT NOT NULL DEFAULT 'info',
            title TEXT NOT NULL,
            message TEXT NOT NULL DEFAULT '',
            is_read INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );
        """
    )

    # Migrate legacy per-project notes text into notes table once (without clearing v1 column)
    existing_legacy = conn.execute(
        "SELECT id, name, notes, updated_at FROM projects WHERE TRIM(notes) != ''"
    ).fetchall()
    for row in existing_legacy:
        exists_note = conn.execute(
            "SELECT 1 FROM notes WHERE project_id = ? AND title = ?",
            (row[0], f"{row[1]} — Project Notes"),
        ).fetchone()
        if not exists_note:
            conn.execute(
                """
                INSERT INTO notes (project_id, title, content, tags_json, is_pinned, created_at, updated_at)
                VALUES (?, ?, ?, '["migrated"]', 0, ?, ?)
                """,
                (row[0], f"{row[1]} — Project Notes", row[2], row[3], row[3]),
            )


def _migration_3(conn: sqlite3.Connection) -> None:
    """DevDesk v3.0.0 Personal Developer Operating System schema expansion."""
    _add_column_if_missing(conn, "tasks", "board_status", "TEXT NOT NULL DEFAULT 'todo'")
    _add_column_if_missing(conn, "tasks", "tags_json", "TEXT NOT NULL DEFAULT '[]'")
    _add_column_if_missing(conn, "milestones", "start_date", "TEXT")
    _add_column_if_missing(conn, "milestones", "completed_date", "TEXT")

    # Sync existing task statuses into board_status without altering existing rows' status
    conn.execute("UPDATE tasks SET board_status = 'completed' WHERE status = 'completed' AND board_status = 'todo'")

    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS agent_profiles (
            id TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            provider TEXT NOT NULL DEFAULT '',
            model TEXT NOT NULL DEFAULT '',
            description TEXT NOT NULL DEFAULT '',
            strengths TEXT NOT NULL DEFAULT '',
            limitations TEXT NOT NULL DEFAULT '',
            preferred_tasks TEXT NOT NULL DEFAULT '',
            instructions TEXT NOT NULL DEFAULT '',
            context_budget INTEGER NOT NULL DEFAULT 12000,
            subscription_info TEXT NOT NULL DEFAULT '',
            is_builtin INTEGER NOT NULL DEFAULT 0,
            last_used_at TEXT,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS agent_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            agent_id TEXT NOT NULL,
            project_id INTEGER,
            objective TEXT NOT NULL,
            prompt_markdown TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'planned',
            started_at TEXT,
            completed_at TEXT,
            report TEXT NOT NULL DEFAULT '',
            verified_results TEXT NOT NULL DEFAULT '',
            issues TEXT NOT NULL DEFAULT '',
            next_steps TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_agent_tasks_status ON agent_tasks(status);

        CREATE TABLE IF NOT EXISTS ai_quotas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            service_name TEXT NOT NULL,
            plan_name TEXT NOT NULL DEFAULT '',
            quota_type TEXT NOT NULL DEFAULT 'percentage',
            total_quota REAL,
            remaining_quota REAL,
            usage_percent REAL NOT NULL DEFAULT 0,
            reset_schedule TEXT NOT NULL DEFAULT '',
            reset_at TEXT,
            timezone TEXT NOT NULL DEFAULT 'local',
            low_warning_percent REAL NOT NULL DEFAULT 20,
            notes TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS ai_quota_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quota_id INTEGER NOT NULL,
            remaining_quota REAL,
            usage_percent REAL NOT NULL DEFAULT 0,
            note TEXT NOT NULL DEFAULT '',
            recorded_at TEXT NOT NULL,
            FOREIGN KEY (quota_id) REFERENCES ai_quotas(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_quota_snaps ON ai_quota_snapshots(quota_id);

        CREATE TABLE IF NOT EXISTS knowledge_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER,
            title TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'Technical Note',
            content TEXT NOT NULL DEFAULT '',
            tags_json TEXT NOT NULL DEFAULT '[]',
            related_ids_json TEXT NOT NULL DEFAULT '[]',
            is_pinned INTEGER NOT NULL DEFAULT 0,
            is_favorite INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_kb_project ON knowledge_entries(project_id);

        CREATE TABLE IF NOT EXISTS snippets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER,
            title TEXT NOT NULL,
            language TEXT NOT NULL DEFAULT 'python',
            description TEXT NOT NULL DEFAULT '',
            code TEXT NOT NULL,
            tags_json TEXT NOT NULL DEFAULT '[]',
            is_favorite INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_snippets_lang ON snippets(language);

        CREATE TABLE IF NOT EXISTS journal_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entry_date TEXT NOT NULL,
            project_id INTEGER,
            work_completed TEXT NOT NULL DEFAULT '',
            challenges TEXT NOT NULL DEFAULT '',
            bugs_solved TEXT NOT NULL DEFAULT '',
            lessons_learned TEXT NOT NULL DEFAULT '',
            decisions_made TEXT NOT NULL DEFAULT '',
            next_steps TEXT NOT NULL DEFAULT '',
            tags_json TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_journal_date ON journal_entries(entry_date);

        CREATE TABLE IF NOT EXISTS workspaces (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            project_id INTEGER NOT NULL,
            open_explorer INTEGER NOT NULL DEFAULT 1,
            open_powershell INTEGER NOT NULL DEFAULT 0,
            open_editor INTEGER NOT NULL DEFAULT 1,
            start_focus INTEGER NOT NULL DEFAULT 0,
            notes TEXT NOT NULL DEFAULT '',
            last_launched_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
        );
        """
    )

    # Seed built-in configurable AI agent profiles (idempotent)
    now = _now()
    builtins = [
        ("antigravity", "Google Antigravity", "Google", "", "Autonomous coding agent IDE & workspace.", "Multi-step autonomous edits, testing, planning.", "Quota-limited per week.", "Feature builds, refactors, full-stack milestones", "Work autonomously through prioritized milestones, run automated tests after changes, and keep explanations concise.", 16000),
        ("hermes", "Hermes Agent", "Custom", "", "Structured local/autonomous engineering agent.", "Disciplined verification and convention adherence.", "Depends on configured model.", "Targeted fixes, code review, verification", "Follow repository conventions strictly, verify each change with targeted checks, and report concrete outcomes clearly.", 12000),
        ("chatgpt", "ChatGPT", "OpenAI", "", "General-purpose reasoning & code assistant.", "Broad explanations, debugging, architecture review.", "No direct local filesystem access unless integrated.", "Design review, debugging, docs, snippets", "Provide structured, copy-ready guidance and code changes tailored to the exact stack and constraints listed below.", 12000),
        ("claude", "Claude", "Anthropic", "", "Long-context coding and analysis assistant.", "Clear refactoring, long-context reasoning.", "Rate/usage caps apply per plan.", "Refactoring, architecture review, docs", "Be precise, avoid unnecessary rewrites, preserve existing interfaces, and explain tradeoffs briefly.", 20000),
        ("codex", "Codex", "OpenAI", "", "Dedicated coding agent for repository tasks.", "Focused patches, test generation.", "Needs clear acceptance criteria.", "Bug fixes, tests, focused PRs", "Make minimal targeted patches matching repository style and include concise verification notes.", 12000),
        ("gemini", "Gemini", "Google", "", "Multimodal and large-context AI assistant.", "Large context, rapid exploration.", "Manual copy/paste unless using IDE.", "Research, planning, code analysis", "Keep answers grounded in the supplied context; never assume unprovided file contents.", 16000),
        ("generic", "Generic Coding Agent", "Custom", "", "Fallback profile for any coding assistant.", "Portable template.", "None.", "Any development task", "Inspect project structure carefully, preserve existing functionality, and avoid unnecessary dependencies.", 12000),
    ]
    for row in builtins:
        conn.execute(
            """
            INSERT OR IGNORE INTO agent_profiles
                (id, display_name, provider, model, description, strengths, limitations, preferred_tasks, instructions, context_budget, is_builtin, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (*row, now),
        )


def _migration_4(conn: sqlite3.Connection) -> None:
    """DevDesk v3.3.0 Unified AI Productivity Center schema expansion."""
    _add_column_if_missing(conn, "ai_quotas", "custom_unit", "TEXT NOT NULL DEFAULT ''")
    _add_column_if_missing(conn, "ai_quotas", "est_per_task", "REAL")

    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS ai_workflows (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER,
            agent_id TEXT NOT NULL DEFAULT 'antigravity',
            task_type TEXT NOT NULL DEFAULT 'continue',
            objective TEXT NOT NULL,
            prompt_markdown TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'draft',
            handoff_id INTEGER,
            agent_task_id INTEGER,
            parent_workflow_id INTEGER,
            quota_before REAL,
            quota_after REAL,
            completion_report TEXT NOT NULL DEFAULT '',
            verified_results TEXT NOT NULL DEFAULT '',
            issues TEXT NOT NULL DEFAULT '',
            next_steps TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            completed_at TEXT,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL,
            FOREIGN KEY (handoff_id) REFERENCES handoff_history(id) ON DELETE SET NULL,
            FOREIGN KEY (agent_task_id) REFERENCES agent_tasks(id) ON DELETE SET NULL,
            FOREIGN KEY (parent_workflow_id) REFERENCES ai_workflows(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_ai_wf_project ON ai_workflows(project_id);
        CREATE INDEX IF NOT EXISTS idx_ai_wf_status ON ai_workflows(status);

        CREATE TABLE IF NOT EXISTS ai_session_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            agent_id TEXT NOT NULL DEFAULT 'antigravity',
            project_id INTEGER,
            remaining_quota REAL NOT NULL DEFAULT 100,
            quota_unit TEXT NOT NULL DEFAULT '%',
            time_budget_min INTEGER NOT NULL DEFAULT 120,
            notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS ai_plan_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            priority TEXT NOT NULL DEFAULT 'medium',
            est_quota REAL NOT NULL DEFAULT 0,
            est_duration_min INTEGER NOT NULL DEFAULT 15,
            actual_quota REAL,
            actual_duration_min INTEGER,
            status TEXT NOT NULL DEFAULT 'planned',
            sort_order INTEGER NOT NULL DEFAULT 0,
            depends_on_id INTEGER,
            linked_workflow_id INTEGER,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (plan_id) REFERENCES ai_session_plans(id) ON DELETE CASCADE,
            FOREIGN KEY (linked_workflow_id) REFERENCES ai_workflows(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_ai_plan_tasks ON ai_plan_tasks(plan_id);
        """
    )


def _migration_5(conn: sqlite3.Connection) -> None:
    """DevDesk v3.5.0 Portfolio Studio Pro drafts schema."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS portfolio_drafts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER,
            doc_type TEXT NOT NULL DEFAULT 'github_readme',
            title TEXT NOT NULL,
            content_markdown TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL
        );
        CREATE INDEX IF NOT EXISTS idx_portfolio_drafts_proj ON portfolio_drafts(project_id);
        """
    )


MIGRATIONS = [
    (1, "Baseline v1.0 schema", _migration_1),
    (2, "DevDesk v2.0 schema expansion", _migration_2),
    (3, "DevDesk v3.0 Personal Developer OS schema", _migration_3),
    (4, "DevDesk v3.3 Unified AI Productivity Center schema", _migration_4),
    (5, "DevDesk v3.5 Portfolio Studio Pro schema", _migration_5),
]


def run_migrations(conn: sqlite3.Connection) -> list[int]:
    """Run any pending migrations inside transactions. Returns applied version numbers."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            description TEXT NOT NULL,
            applied_at TEXT NOT NULL
        )
        """
    )
    applied_rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
    applied = {int(r[0]) for r in applied_rows}
    newly_applied: list[int] = []

    for version, desc, fn in MIGRATIONS:
        if version in applied:
            continue
        try:
            conn.execute("BEGIN")
            fn(conn)
            conn.execute(
                "INSERT INTO schema_migrations (version, description, applied_at) VALUES (?, ?, ?)",
                (version, desc, _now()),
            )
            conn.commit()
            newly_applied.append(version)
        except Exception:
            conn.rollback()
            raise
    return newly_applied


def get_schema_version(conn: sqlite3.Connection) -> int:
    try:
        row = conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()
        return int(row[0]) if row and row[0] is not None else 0
    except sqlite3.OperationalError:
        return 0
