# Changelog

## v2.0.0 — 2026-12-20

### Added
- **Versioned SQLite Migrations** (`backend/migrations.py`): Transactional schema migrations preserving all v1.0.0 data.
- **AI Agent Handoff Center** (`backend/handoff.py`, `frontend/js/views/ai_handoff.js`): Configurable agent profiles (Antigravity, Hermes, ChatGPT, Generic), 11 handoff types, structured project memory, deterministic compression modes (`concise`, `standard`, `detailed`, `custom`), saved templates, handoff history, and manual agent report import.
- **Project Intelligence & Milestones** (`backend/intelligence.py`): Build systems, package managers, README/LICENSE/tests/AGENTS.md presence checks, extended metadata (status, priority, tags), structured AI memory, and task-linked milestones with calculated progress.
- **Git Intelligence**: 90-day local commit heatmap, local branch listing, inactivity duration, and status filtering (still strictly read-only).
- **Focus Mode**: Explicit timestamp-based work sessions (stopwatch, focus timer, break timer), pause/resume/finish, history, daily/weekly totals, and per-project time tracking.
- **Universal Workspace Search**: Searches projects, notes, tasks, commands, milestones, and handoff history via `Ctrl+K`.
- **Developer Storage Intelligence** (`backend/storage.py`): Read-only background artifact scanner avoiding symlinks/junctions/reparse points and double-counting, with cancellation and progress reporting.
- **Lightweight System Monitor** (`backend/sysmon.py`): Real CPU, RAM, disk, battery, uptime, DevDesk process memory, and optional `nvidia-smi` GPU telemetry.
- **Portfolio Studio**: Transparent readiness checklist and 6 deterministic copy/export templates.
- **Analytics & Reporting**: Real local data breakdowns for status, languages, 30-day commit trends, tasks, focus, and milestone progress.
- **Backup & Restore** (`backend/backup.py`): Online SQLite backup, bounded retention, versioned JSON export, validated import preview, explicit confirmation, and automatic pre-restore backup.
- **Bounded Background Job Manager** (`backend/jobs.py`): Deduplicated concurrent background jobs with progress and cancellation.
- **Shell Upgrades**: Grouped sidebar navigation, Quick-Create menu, Notification Center popover, live Focus session pill, and customizable dashboard widgets.

### Security
- Preserved localhost-only binding, strict `Host`/`Origin`/`X-DevDesk-CSRF` checks, CSP, safe `shell=False` subprocesses, parameterized SQLite queries, and strict sensitive-file exclusions.
- Added safe minimal Markdown renderer and `allowed_roots` validation for `/api/storage/open`.
- Blocked symlink/junction/reparse-point traversal during storage scans.

## v1.0.0 — 2026-12-20
- Initial local developer workspace MVP.
