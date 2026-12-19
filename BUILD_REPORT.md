# DevDesk v2.1.0 — Build Report

**Date:** 2026-12-20  
**Version:** 2.1.0 (SQLite schema v2)  
**Baseline:** `430a10b` (tag `v2.0.0`, branch `main`)  
**Workspace:** `C:\Projects\DevDesk`

## Bugs Discovered & Fixed
1. **Missing language badges on DevDesk itself**: `backend/discovery.py` previously only inspected root-level manifest files (`pyproject.toml`, `package.json`). Upgraded `detect_stack()` to perform a bounded 2-level scan of source directories (skipping `.git`, `node_modules`, `.venv`, `build`, `dist`, `target`, `data`), accurately detecting `['Python', 'JavaScript', 'HTML/CSS']` on DevDesk itself. Added a `Rescan Stacks` button on Projects (`/api/projects/rescan-stacks`).
2. **`DevDesk RAM: —` in System Monitor**: `backend/sysmon.py` called `GetProcessMemoryInfo` without explicit 64-bit `ctypes` `argtypes`/`restype`, truncating the `HANDLE`. Fixed with `wintypes.HANDLE` and `K32GetProcessMemoryInfo`, plus added DevDesk CPU%, GPU temperature (`temperature.gpu`), and hardware info. Now reports real process memory (`31.9 MB` measured).
3. **Commit chart ending on Dec 19 despite a Dec 20 commit**: `backend/server.py` bucketed commits using UTC (`datetime.now(timezone.utc).date()`). Added `_commit_local_date()` using local timezone dates so commits made at e.g. `02:15 IST` Dec 20 appear on Dec 20.

## Completed v2.1.0 Improvements
- **Design System & Shell**: Comfortable / Compact density mode (`[data-density="compact"]`), collapsible sidebar groups (persisted), keyboard shortcuts modal (`?` / `Ctrl+/`), `Alt+1..4` quick navigation, deterministic colored project avatars.
- **Overview Dashboard**: Local calendar date heading, 7d / 14d / 30d commit range toggle, recent AI handoffs widget, upcoming milestones widget, widget order support, lightweight cached system summary (no blocking `nvidia-smi`).
- **Projects**: Colored avatars, `Rescan Stacks` button.
- **AI Handoff Center**: Resizable split-pane layout, editable raw prompt editor, safely rendered Markdown preview toggle, fullscreen editor mode, local draft persistence, searchable history, and conservative local heuristic warnings for likely credentials (`detect_likely_secrets()`).
- **Focus Mode**: Animated SVG circular countdown ring, 15/25/50/90m presets, distraction-free fullscreen mode, optional Web Audio chime, cancel control.
- **System Monitor**: SVG sparkline charts for CPU/RAM/GPU, GPU temperature badge, configurable sampling interval (`2s`/`3s`/`5s`/`10s`), hardware & power summary.
- **Portfolio Studio**: Transparent readiness percentage badge and progress bar.
- **Desktop Launch Mode**: Optional `--app` flag (`python -m backend --app`) to launch in standalone Edge/Chrome app window with fallback.

## Database Preservation & Backup
- Pre-v2.1 consistent SQLite backup created at `data/backups/devdesk-pre-v2.1-backup.db` (122,880 bytes, schema v2).
- Schema remained v2 (no destructive changes); all existing data preserved intact.

## Test & Verification Results
- **Automated `unittest` Suite**: **15/15 passed (7.969s)** — includes regression tests for nested stack detection, 64-bit Windows process RAM, secret-warning heuristic, and local timezone date bucketing.
- **Live Timed Smoke Test** (`127.0.0.1:4196`): All 15 tested routes/modules returned **HTTP 200**.
  - `/api/health`: 26.7ms (`version: 2.1.0`, `schema_version: 2`)
  - `/api/git-activity`: 21.3ms (cached)
  - `/api/handoffs`: 36.3ms
  - `/api/sessions`: 30.3ms
  - `/api/dashboard?days=14`: 422.0ms
  - `/api/analytics`: 89.1ms
  - `/api/backups`: 47.7ms
  - `/api/bootstrap`: 1811.5ms (cold Git discovery cache warm-up)
  - `/api/system`: 1773.5ms (includes live `nvidia-smi` call)
  - Measured `DevDesk RAM`: **31.9 MB**, `GPU Temp`: **46.0°C**.
- **Visual Browser Review**: Not executed in this session (no screenshots captured).

## Launch Instructions
```powershell
cd C:\Projects\DevDesk
.\run.bat
```
Optional standalone desktop app window:
```powershell
python -m backend --app
```
