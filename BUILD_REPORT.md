# DevDesk v3.0.0 — Build Report

**Date:** 2026-12-20  
**Version:** 3.0.0 (SQLite schema v3)  
**Baseline:** `e5af087` (v2.1.0, branch `main`)  
**Workspace:** `C:\Projects\DevDesk`

## Completed Milestones
- **Migration v3 (`backend/migrations.py`)**: Transactional, idempotent upgrade from schema v2 → v3 preserving all existing projects, tasks, notes, commands, milestones, sessions, handoffs, and settings. Adds `agent_profiles` (7 built-ins), `agent_tasks`, `ai_quotas`, `ai_quota_snapshots`, `knowledge_entries`, `snippets`, `journal_entries`, `workspaces`, Kanban `board_status` on `tasks`, and `start_date`/`completed_date` on `milestones`.
- **AI Agent Management Center**: Configurable profiles (Google Antigravity, Hermes Agent, ChatGPT, Claude, Codex, Gemini, Generic) and manual user-controlled Agent Task Tracker (`planned`, `running`, `awaiting_approval`, `needs_review`, `completed`, `failed`).
- **AI Usage & Quota Tracker**: Manual usage percentage/exact quota tracking, remaining progress bars, reset countdown, low-quota alerts, and snapshot history. Zero external API calls or scraping.
- **Developer Knowledge Base**: Local searchable notes with categories, tags, pinned entries, safe Markdown preview, and copy.
- **Developer Snippet Vault**: Copy-only code snippet library (14 languages) with lightweight safe local syntax highlighting, favorites, and search.
- **Development Journal**: Daily logs with tags, search, and deterministic 7-day weekly progress summary export.
- **Safe Workspace Launcher**: Allowlisted Explorer, PowerShell, and detected editor launch profiles. Never executes arbitrary scripts.
- **Environment Inspector**: Read-only bounded PATH inspection for 16 development tools with caching and no secret env var exposure.
- **Dependency Intelligence**: Static manifest and lockfile parsing (`requirements.txt`, `pyproject.toml` via stdlib `tomllib`, `package.json`, `Cargo.toml`, `pubspec.yaml`, Gradle).
- **Non-blocking System Monitor**: Moved `nvidia-smi` polling into a background daemon thread so `/api/system` responds immediately with cached GPU metrics instead of blocking.
- **Grouped Shell Navigation**: Clean 5-group collapsible sidebar (`Workspace`, `AI Workflows`, `Knowledge`, `Intelligence`, `System`).

## Database Preservation & Backup
- Pre-v3.0 consistent online SQLite backup created at `data/backups/devdesk-pre-v3-backup.db` (122,880 bytes, schema v2).
- Automated migration test verified zero row loss and idempotent re-runs on a disposable copy of the real backup.

## Deferred / Noted Items
- **Visual browser review & screenshots**: Not executed in this session (no screenshots captured).
- **Native Windows system tray & MSI installer**: Deferred to preserve the zero-dependency Python stdlib core; `python -m backend --app` provides standalone Edge/Chrome app-window launch.
- **Kanban UI board toggle**: Backend `board_status` column and `PATCH /api/tasks/:id` support are implemented and tested; full drag-and-drop UI columns remain a follow-up enhancement.
- **FTS5 full-text virtual table**: Search uses fast parameterized `LIKE` queries across tables for portability.

## Launch Instructions
```powershell
cd C:\Projects\DevDesk
.\run.bat
```
Optional standalone app window:
```powershell
python -m backend --app
```
