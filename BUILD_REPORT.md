# DevDesk v3.6.0 — Build Report

**Date:** 2026-12-20  
**Version:** 3.6.0 (SQLite schema v5)  
**Baseline:** DevDesk v3.5.0 (`main`)  
**Workspace:** `C:\Projects\DevDesk`

## Completed Objectives
1. **Windows Desktop Integration** (`backend/instance.py`, `backend/__main__.py`, `tools/create_shortcut.ps1`, `tools/remove_shortcut.ps1`): Single-instance lock (`data/devdesk.instance.json`) with `/api/health` ownership verification, stale lock recovery, readiness polling before launching window, clean lock cleanup on shutdown, and optional no-admin Desktop/Start Menu shortcut scripts.
2. **Workspace Session & Draft Recovery** (`frontend/js/drafts.js`, `frontend/js/app.js`): Persists last visited route honoring `startup_mode` (`restore` / `overview`) and reusable localStorage draft recovery helper. Focus sessions continue to use persisted UTC timestamps across restarts.
3. **Diagnostics & Maintenance Center** (`backend/diagnostics.py`, `frontend/js/views/diagnostics.js`): Runs SQLite integrity, foreign-key, required-file, data-dir, disk-space, and backup checks; generates a path-redacted diagnostic report; supports backup creation/verification, Git cache clearing, opening the data directory, and clearing temporary recovery drafts.

## Database Preservation
- Pre-v3.6 consistent SQLite backup saved at `data/backups/devdesk-pre-v3.6-backup.db` (`184,320` bytes, schema v5).
- No schema changes; all existing user records preserved intact.

## Verification
- `node --check` passed on every ES module under `frontend/js/`.
- Automated `unittest` suite expanded with `InstanceAndDiagnosticsTests` (stale instance recovery, SQLite integrity diagnostics, backup verification, report path redaction).
- Portable distribution rebuilt at `dist/DevDesk-v3.6.0-portable.zip`.
- **Browser Visual Verification**: Not performed in this session (no screenshots captured).

## Optional Shortcut Commands
```powershell
powershell -ExecutionPolicy Bypass -File tools\create_shortcut.ps1
powershell -ExecutionPolicy Bypass -File tools\create_shortcut.ps1 -StartMenu
powershell -ExecutionPolicy Bypass -File tools\remove_shortcut.ps1
```

## Launch Instructions
```powershell
cd C:\Projects\DevDesk
.\run.bat
```
