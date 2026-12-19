# DevDesk v3.1.0 — Build Report

**Date:** 2026-12-20  
**Version:** 3.1.0 (SQLite schema v3)  
**Baseline:** `a740a63` (v3.0.0, branch `main`)  
**Workspace:** `C:\Projects\DevDesk`

## Bugs Discovered & Fixed
1. **Windows loopback `WinError 10053` on 403 rejections**: `_send_error_json()` in `backend/server.py` now drains small unread request bodies before responding so CSRF/origin rejections reliably deliver HTTP 403 instead of aborting the socket.
2. **Incomplete v3 backup/export**: `Database.export_data()` in `backend/db.py` now exports every v3 table (`agent_profiles`, `agent_tasks`, `ai_quotas`, `ai_quota_snapshots`, `knowledge_entries`, `snippets`, `journal_entries`, `workspaces`).
3. **Incomplete universal search (`Ctrl+K`)**: Extended `universal_search()` in `backend/db.py` and icon mappings in `frontend/js/palette.js` across all v3 tables.
4. **PowerShell profile hardening**: Added `-NoProfile` to `powershell.exe` launch arguments in `backend/actions.py`.

## Completed v3.1.0 Improvements
- **5-Column Kanban Board & Milestone Roadmap UI** (`frontend/js/views/notes_tasks.js`): Backlog / To Do / In Progress / Review / Completed columns with accessible `<select>` status controls + optional drag-and-drop, filters, and a visual milestone roadmap.
- **Portable Distribution Builder** (`tools/build_portable.py`): Produced clean, personal-data-free `dist/DevDesk-v3.1.0-portable.zip` (65 files, 174,980 bytes).
- **Release Docs**: Added `CONTRIBUTING.md` and `SECURITY.md`, updated `CHANGELOG.md` and `BUILD_REPORT.md`.

## Database Preservation & Backup
- Pre-v3.1 consistent SQLite backup saved at `data/backups/devdesk-pre-v3.1-backup.db` (184,320 bytes, schema v3, 22 tables).
- All existing user records preserved intact.

## Verification Status
- **Automated `unittest` Suite**: Run via `python -m unittest discover -s tests -v`.
- **Portable ZIP**: `C:\Projects\DevDesk\dist\DevDesk-v3.1.0-portable.zip` (65 files, 174,980 bytes).
- **Visual Browser Review**: Not executed in this session (no screenshots captured).

## Launch Instructions
```powershell
cd C:\Projects\DevDesk
.\run.bat
```
Optional standalone app window:
```powershell
python -m backend --app
```
