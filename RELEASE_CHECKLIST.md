# DevDesk v3.9.0 — Release Acceptance Checklist

Clearly separates **automated verification**, **Windows process verification**, **actual browser verification**, and **user-acceptance checks**.

## 1. Automated Backend & Security Verification
- [x] **Database schema v3→v5 migration** — Verified on disposable copy of `data/backups/devdesk-pre-v38-20261219T214654Z.db` (21→25 tables, all original rows preserved, `settings` 15→16 with new `startup_mode` default, `integrity_check: ok`, `foreign_key_check: []`, reopen & idempotence verified).
- [x] **Atomic Windows single-instance lock** — `SingleInstanceLock` uses Windows Named Mutex (`Local\DevDesk_<sha256>`) via `ctypes` kernel32; verified across two real competing Python subprocesses on a path with spaces and Unicode (`test_concurrent_single_instance_mutex_windows`).
- [x] **Per-instance nonce & data-dir hash ownership** — `/api/health` includes `instance_nonce` & `data_dir_hash`; `verify_devdesk_health` & `detect_existing_instance` reject legacy/mismatched responses even when `app == "DevDesk"` (`test_nonce_ownership_rejects_generic_health`).
- [x] **HTTP security** — Loopback-only binding (`127.0.0.1`), `Host`, `Origin`, `X-DevDesk-CSRF`, DNS rebinding check, `DevDeskHandler.timeout = 15`, malformed `Content-Length` → `400`, `_body_read` guard preventing `WinError 10053`, sanitized `500` errors.
- [x] **Git & filesystem security** — `core.fsmonitor=false`, `core.pager=cat`, `core.quotepath=false`, `diff.external=`, `gc.auto=0`, `--no-ext-diff`, `--no-textconv`; bounded stdout collection during `get_git_diff()`; sensitive-file diff filtering handles renamed files (`rename from`), quoted paths, and excluded parent directories (`test_git_diff_blocks_renamed_and_quoted_sensitive_files`); UNC/device/ADS/traversal/symlink/reparse rejection.
- [x] **Frontend XSS safety audit** — `renderSafeMarkdown()` calls `escapeHtml()` before formatting and does not render raw HTML or `[text](url)` links.
- [x] **JavaScript syntax check** — `node --check` passed on all ES modules under `frontend/js/`.
- [x] **Protected milestone backup retention** (`backend/backup.py`, `frontend/js/views/settings.js`) — Automatic retention prunes only `rolling` backups; `pre-v*`, `milestone`, `protected`, and `baseline` backups are preserved (`test_backup_retention_protects_milestone_backups`).
- [x] **Git subprocess pipe cleanup** (`backend/code_explorer.py`) — Capped stderr drain thread + `finally:` pipe close & reap; zero `ResourceWarning`s (`test_git_diff_closes_pipes_without_resource_warnings`).
- [x] **Portable archive cleanliness, SHA-256 & dual clean launch** — `dist/DevDesk-v3.9.0-portable.zip` (85 files, `239,613` bytes, 0 flagged entries, SHA-256 sidecar verified). Launched cleanly from paths with spaces & Unicode against **both** a fresh DB and a disposable v3 DB copy (migrated to schema v5).

## 2. Draft Recovery Integration Coverage
- [x] **Portfolio Studio Pro** (`frontend/js/views/portfolio.js`) — Wired `saveDraft`, `loadDraft`, `clearDraft` with debounced auto-save and non-destructive Restore/Discard recovery banner.
- [x] **AI Handoff Center** (`frontend/js/views/ai_handoff.js`) — Wired `saveDraft`, `loadDraft`, `clearDraft` for manual prompt edits.
- [x] **AI Workflow Center** (`frontend/js/views/ai_workflows.js`) — Prompt editor & completion report editor wired with Restore/Discard banners.
- [x] **Knowledge Base** (`frontend/js/views/knowledge.js`) — Entry content wired with Restore/Discard banner.
- [x] **Development Journal** (`frontend/js/views/journal.js`) — Daily work completed wired with Restore/Discard banner.
- [x] **Project Notes** (`frontend/js/views/notes_tasks.js`) — Per-project note editor wired with Restore/Discard banner.
- [x] **Diagnostics** (`frontend/js/views/diagnostics.js`) — Wired `clearAllRecoverySession()`.

## 3. Manual / Actual Browser Acceptance Checklist (Pending User Verification)
*No browser automation tooling was executed in this session.*
- [ ] Application startup via `.\run.bat` and `python -m backend --app` (upgrades `data/devdesk.db` from schema v3→v5 on first normal launch).
- [ ] Navigation across all routes & sidebar collapse/expand state.
- [ ] Themes (`dark`, `oled`, `light`, `system`) & accent presets/custom hex.
- [ ] Project discovery, manual add/edit/pin/favorite, and Project Intelligence view.
- [ ] Code Explorer tree, source viewer, project-wide search, and Git diff viewer.
- [ ] AI Context Basket, AI Workflow Center, AI Quota Tracker, and Session Planner.
- [ ] Kanban board status transitions & Focus timer persistence across refresh.
- [ ] Portfolio Studio draft save, edit, recovery banner, and Activity Timeline.
- [ ] Universal search (`Ctrl+K`) and Diagnostics / Backup creation & verification.
- [ ] Restart DevDesk and verify single-instance reuse + session restoration.
