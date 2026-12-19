# DevDesk v3.9.0 — Build & Verification Report

**Version:** `3.9.0` (Open-Source Release Candidate)  
**Schema Version:** `5` (migrations 1–5)  
**Date:** 2026-12-20  
**Portable Archive:** `dist/DevDesk-v3.9.0-portable.zip` (**85 files, 239,613 bytes**)  
**SHA-256:** `978383dc9e34d5756368be917e5ffdef3c6ca6fba5249ea0fd62ef0ec29dd62f` (`dist/DevDesk-v3.9.0-portable.zip.sha256`)

## Verification Summary
- **Automated Python test suite**: **37/37 passed in 28.143s** (`OK`, zero `ResourceWarning`s), including new `ReleasePrepV39Tests`:
  - `test_backup_retention_protects_milestone_backups`
  - `test_git_diff_closes_pipes_without_resource_warnings`
- **JavaScript syntax validation**: `node --check` passed on all ES modules under `frontend/js/`.
- **Git diff whitespace check**: `git diff --check` exited `0` (only CRLF line-ending notices).
- **Portable RC archive & clean launch**: Verified `flagged: []`, SHA-256 sidecar match, clean launch from spaces + Unicode paths (`DevDesk RC Tést fresh` and `DevDesk RC Tést migrated-v3`) against both a fresh DB and a disposable v3 backup copy (auto-migrated to schema v5).
- **Interactive browser verification**: Pending manual user acceptance ([RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md)) prior to tagging v4.0 stable.
