# DevDesk v3.4.0 — Build Report

**Date:** 2026-12-20  
**Version:** 3.4.0 (SQLite schema v4)  
**Baseline:** DevDesk v3.3.0 (`main`)  
**Workspace:** `C:\Projects\DevDesk`

## Completed Objectives
1. **Project Intelligence Center** (`backend/project_intel.py`, `frontend/js/views/intelligence.js`): Bounded read-only inspection (`max_files=500`, `max_depth=4`, 120s cache with explicit refresh) reporting structure, LOC, documentation, tooling, testing, Git readiness, management counts, and deterministic recommendations.
2. **Local Code Explorer** (`backend/code_explorer.py`, `frontend/js/views/code_explorer.js`): Read-only lazy-loaded file tree, safe syntax-highlighted source viewer with line numbers, word wrap, safe Markdown preview, bounded literal project-wide search (max 600 files / 120 matches / depth 6), and read-only staged/unstaged Git diff viewer (80 KB cap).
3. **AI Context Integration**: Integrated AI Context Basket panel right inside Code Explorer — add/remove files or diffs, live char/approx token budget bar, copy Markdown, or save directly as a linked AI Workflow.

## Security & Limits
- Every path resolved strictly inside the registered project root.
- Rejects traversal (`..`), absolute paths, null bytes, symlinks, Windows junctions/reparse points, excluded dirs (`.git`, `node_modules`, `.venv`, `build`, `dist`, `target`, `__pycache__`), sensitive files (`.env*`, keys, credentials, `.db`, `.log`), files `> 512 KB`, and binary content (null bytes).

## Database Preservation
- Pre-v3.4 consistent SQLite backup saved at `data/backups/devdesk-pre-v3.4-backup.db` (`184,320` bytes, schema v4).
- No schema changes; all user data preserved intact.

## Verification
- `node --check` passed on every ES module under `frontend/js/`.
- Automated `unittest` suite expanded with 6 dedicated `CodeExplorerAndIntelTests` methods.
- Portable distribution rebuilt at `dist/DevDesk-v3.4.0-portable.zip`.
- **Visual browser verification**: Not performed in this session (no screenshots captured).

## Launch Instructions
```powershell
cd C:\Projects\DevDesk
.\run.bat
```
