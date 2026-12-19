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


MIGRATIONS = [
    (1, "Baseline v1.0 schema", _migration_1),
    (2, "DevDesk v2.0 schema expansion", _migration_2),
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
