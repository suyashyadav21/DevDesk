# DevDesk v3.3.0 — Build Report

**Date:** 2026-12-20  
**Version:** 3.3.0 (SQLite schema v4)  
**Baseline:** DevDesk v3.2.1 (`main`)  
**Workspace:** `C:\Projects\DevDesk`

## Completed Objectives
1. **Unified AI Workflow Center** (`backend/ai_center.py`, `frontend/js/views/ai_workflows.js`): Linked project → agent → prompt → handoff snapshot → agent task → manual status tracking → sanitized completion report → manual quota before/after delta → follow-up workflow chain.
2. **Advanced Manual AI Quota Management** (`backend/ai_center.py`, `frontend/js/views/ai_quotas.js`): Custom units, snapshot-to-snapshot consumption delta averages, and clearly labeled estimated remaining tasks. Zero external calls or scraping.
3. **AI Development Session Planner** (`backend/ai_center.py`, `frontend/js/views/ai_planner.js`): Manual remaining quota & time budgets, ordered task list, live budget warnings, completion actuals, and Workflow Center links.

## New Database Tables (Migration v4)
- `ai_workflows` (FKs to `projects`, `handoff_history`, `agent_tasks`, self-ref `parent_workflow_id`)
- `ai_session_plans` (FK to `projects`)
- `ai_plan_tasks` (FKs to `ai_session_plans`, `ai_workflows`)
- Added `custom_unit` & `est_per_task` to `ai_quotas`.
- Pre-v3.3 consistent SQLite backup saved at `data/backups/devdesk-pre-v3.3-backup.db` (`184,320` bytes, schema v3).
- All 3 new tables included in `export_data()` and `universal_search()`.

## Verification
- `node --check` JS syntax validation on every ES module under `frontend/js/`.
- Automated `unittest` suite expanded with `test_v33_ai_productivity_center`.
- Portable distribution rebuilt at `dist/DevDesk-v3.3.0-portable.zip`.
- **Visual browser verification**: Not performed in this session (no screenshots captured).

## Launch Instructions
```powershell
cd C:\Projects\DevDesk
.\run.bat
```
Optional standalone app window:
```powershell
python -m backend --app
```
