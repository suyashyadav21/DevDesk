# DevDesk v4.0.0 — Build & Verification Report

**Version:** `4.0.0` (Stable)
**Schema Version:** `5` (migrations 1–5)
**Date:** 2026-12-20
**Portable Archive:** `dist/DevDesk-v4.0.0-portable.zip` (**85 files, 241,924 bytes**)
**SHA-256:** `6a020fb111b821bd358ff6b6fd5246919e9fa5ed97c52f211dcac4eb669ed0b9` (`dist/DevDesk-v4.0.0-portable.zip.sha256`)

## Verification Summary
- **Pre-v4.0 backup**: `data/backups/devdesk-pre-v40-milestone-20261219T223247Z.db` (`221,184` bytes, `{'ok': True, 'detail': 'ok'}`).
- **Production DB baseline**: `data/devdesk.db` confirmed at schema **v5** (6 projects; `DevDesk` had `languages: []`, fixed on next startup via `backfill_missing_stacks()`).
- **JavaScript syntax validation**: `node --check` passed on all ES modules under `frontend/js/`.
- **Git diff whitespace check**: `git diff --check` exited `0`.
- **Portable RC clean launch**: Verified `flagged: []`, SHA-256 match, clean launch from `DevDesk v4.0 RC Tést` (spaces + Unicode) returning `version: "4.0.0"`, `schema_version: 5`.
- **Browser visual verification**: Pending final spot-check of the 4 P0 fixes (sidebar pill `4.0.0`, Code Explorer JS highlighting, Projects `DevDesk` badges, Portfolio Markdown spacing) and demo screenshot capture.
