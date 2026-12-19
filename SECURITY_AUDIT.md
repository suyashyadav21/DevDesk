# DevDesk v3.9.0 — Security & Reliability Audit

**Date:** 2026-12-20  
**Baseline:** DevDesk v3.8.0 (`main`)  
**Release Candidate:** `dist/DevDesk-v3.9.0-portable.zip` (with SHA-256 sidecar)

## v3.9.0 Findings & Fixes

| ID | Severity | Component | Finding | Fix Implemented | Regression Test |
|---|---|---|---|---|---|
| F-12 | **Medium** | `backend/backup.py` | `prune_backups()` only exempted filenames containing `pre-v2`, allowing other historical pre-version backups (e.g. `devdesk-pre-v3-backup.db`) to be deleted during retention. | Added `classify_backup()` & `is_protected_backup()` protecting `pre-v`, `milestone`, `protected`, and `baseline` backups permanently; retention applies strictly to rolling backups. | `test_backup_retention_protects_milestone_backups` |
| F-13 | **Medium** | `backend/code_explorer.py` | `get_git_diff()` left `Popen` stdout/stderr pipes unclosed (`ResourceWarning`) and did not drain stderr concurrently, risking pipe deadlock on verbose errors. | Added capped daemon stderr drain thread and `finally:` block that kills/reaps unexited children and closes `stdout`/`stderr`. | `test_git_diff_closes_pipes_without_resource_warnings` |
| F-14 | **Low** | `frontend/js/views/` | Draft recovery (`drafts.js`) was missing in AI Workflows, Knowledge Base, Journal, and Project Notes. | Wired debounced `saveDraft`/`loadDraft`/`clearDraft` with non-destructive Restore/Discard banners across all four views. | `node --check` + manual checklist |
| F-15 | **Low** | `frontend/js/views/settings.js` | Export link used stale hardcoded filename `devdesk-v3.2-export.json` and backup list did not indicate protected milestone status. | Updated filename to `devdesk-export.json` and added `Protected milestone` / `Rolling` badges. | `node --check` |

## Previous Findings (v3.7.0 – v3.8.0)
- **F-01–F-11**: All prior HTTP, Git, filesystem, nonce ownership, Windows Named Mutex, timeout, and `_body_read` hardening remain active and verified by automated tests.
- **Frontend Audit**: Zero `javascript:` URLs, zero inline `onclick=`/`onerror=` handlers across all views; `renderSafeMarkdown()` calls `escapeHtml()` prior to formatting.

## Residual Risks
- Heuristic credential detection (`detect_likely_secrets()`) reduces accidental leaks in manually entered prompts but cannot guarantee detection of every secret format.
- Interactive visual browser verification remains pending user acceptance (`RELEASE_CHECKLIST.md`) before tagging v4.0 stable.
