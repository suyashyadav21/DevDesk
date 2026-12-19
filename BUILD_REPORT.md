# DevDesk v3.2.0 — Build Report

**Date:** 2026-12-20  
**Version:** 3.2.0 (SQLite schema v3)  
**Baseline:** `e3d6f29` (tag `v3.1.0`, branch `main`)  
**Workspace:** `C:\Projects\DevDesk`

## Design & UX Overhaul Summary
- **Design Tokens (`frontend/styles/tokens.css`)**: Upgraded layered surfaces for Obsidian Dark (`#08080A` / `#0D0D11` / `#111116` / `#191922`), OLED Black (`#000000`), and Warm Light (`#F5F4F0`), added `--surface-highlight`, `--info`/`--info-soft`, `--shadow-xs`, expanded compact density spacing, and refined easing curve.
- **Components (`frontend/styles/components.css`)**: Added subtle inset surface elevation to cards and crisp depth shadows to buttons.
- **Categorized Settings (`frontend/js/views/settings.js`)**: Replaced stacked settings cards with a sticky two-column categorized workspace (9 categories, persisted active category, responsive horizontal tab strip under 820px).
- **Snippet Vault (`frontend/js/views/snippets.js`)**: Added aligned CSS line-number gutters (`code-lined` / `code-line`) with XSS-safe syntax highlighting.
- **Kanban Board (`frontend/js/views/notes_tasks.js`)**: Added color-coded column status dots and `.drag-over` drop-zone highlighting while keeping accessible `<select>` controls.

## Database Preservation
- Pre-v3.2 consistent online SQLite backup created at `data/backups/devdesk-pre-v3.2-backup.db` (`184,320` bytes, schema v3).
- No schema changes; all user data preserved intact.

## Verification
- Automated `unittest` suite, JavaScript syntax validation, and portable ZIP build executed.
- **Visual browser verification**: Not performed in this session (no screenshots captured). Launch `run.bat` to visually inspect Obsidian Dark, OLED Black, Warm Light, Compact density, Settings, Kanban, and Snippet Vault in your browser.

## Launch Instructions
```powershell
cd C:\Projects\DevDesk
.\run.bat
```
Optional standalone app window:
```powershell
python -m backend --app
```
