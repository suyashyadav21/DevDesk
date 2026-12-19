# DevDesk v3.7.0 — Build Report

**Date:** 2026-12-20  
**Version:** 3.7.0 (SQLite schema v5)  
**Baseline:** DevDesk v3.6.0 (`main`)  
**Workspace:** `C:\Projects\DevDesk`

## Summary
Stabilization, security audit, and reliability release fixing 4 verified security/reliability defects (2 High, 2 Medium) documented in [SECURITY_AUDIT.md](SECURITY_AUDIT.md).

## Key Fixes
1. **F-01 (High)**: Disabled `--textconv` / `core.fsmonitor` in `get_git_diff()` and added `_filter_sensitive_diff()`.
2. **F-02 (High)**: Hardened `_run_git()` with `-c core.fsmonitor=false -c core.pager=cat -c gc.auto=0`.
3. **F-03 (Medium)**: Blocked UNC, device, and Windows Alternate Data Stream (`:`) paths in `code_explorer.py`.
4. **F-04 (Medium)**: Added `_safe_dispatch()` error boundary in `server.py` returning clean JSON `400`/`403`/`500` without stack traces.

## Verification
- Pre-v3.7 SQLite backup verified at `data/backups/devdesk-pre-v3.7-backup.db` (`184,320` bytes).
- Portable archive verified clean (zero `.db`, `.env`, `.git`, or `__pycache__` files).
- Expanded `unittest` suite with `SecurityAuditV37Tests` (UNC/ADS rejection, sensitive diff filtering, backup round-trip, malformed API input handling).
- Rebuilt `dist/DevDesk-v3.7.0-portable.zip`.
- **Visual browser verification**: Not performed in this session.
