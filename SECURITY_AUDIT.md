# DevDesk v3.8.0 — Security & Reliability Audit

**Date:** 2026-12-20  
**Baseline:** DevDesk v3.7.0 (`main`)  
**Pre-v3.8 Backup Verified:** `data/backups/devdesk-pre-v38-20261219T214654Z.db` (`184,320` bytes, `integrity_check: ok`)

## v3.8.0 Findings & Fixes

| ID | Severity | Component | Finding | Fix Implemented | Regression Test |
|---|---|---|---|---|---|
| F-06 | **High** | `backend/instance.py`, `backend/__main__.py`, `backend/server.py` | Single-instance locking relied on JSON metadata and generic `app == "DevDesk"` health check, leaving a launch race window and trusting unauthenticated responses. | Implemented `SingleInstanceLock` with Windows Named Mutex (`Local\DevDesk_<sha256>`) via `ctypes` kernel32 + POSIX `fcntl.flock` fallback; added per-instance `instance_nonce` & `data_dir_hash` verification to `/api/health` and `detect_existing_instance()`. | `test_concurrent_single_instance_mutex_windows`, `test_nonce_ownership_rejects_generic_health` |
| F-07 | **High** | `backend/code_explorer.py` | `_filter_sensitive_diff()` checked only unquoted `b/<path>`, missing renamed-from-sensitive files (`rename from .env`), C-quoted paths (`"a/dir/.env"`), and excluded parent directories (`node_modules/...`). | Added `_unquote_git_path()`, `_is_sensitive_diff_path()`, and `_diff_block_is_sensitive()` inspecting `diff --git`, `rename from/to`, `copy from/to`, `---`, `+++`, and parent directory segments. | `test_git_diff_blocks_renamed_and_quoted_sensitive_files` |
| F-08 | **Medium** | `backend/code_explorer.py` | `get_git_diff()` used `capture_output=True`, reading unbounded stdout into RAM before truncating. | Replaced with bounded streaming `Popen` reader capped during collection, plus `-c core.quotepath=false -c diff.external=`. | Verified in diff & explorer tests |
| F-09 | **Medium** | `backend/server.py` | `DevDeskHandler` had no socket read timeout. | Set `DevDeskHandler.timeout = 15`. | `test_http_request_timeout_and_bad_content_length` |
| F-10 | **Medium** | `backend/server.py` | `_send_error_json()` re-read `Content-Length` after `_read_json_body()` had already consumed it, causing hangs and `WinError 10053`. | Tracked `self._body_read` per request (reset at top of `do_*`, set in `_read_json_body()`). | `test_malformed_api_input_returns_clean_400` |
| F-11 | **Medium** | `frontend/js/views/portfolio.js`, `ai_handoff.js` | `drafts.js` (`saveDraft`/`loadDraft`/`clearDraft`) was not wired into any editor view. | Wired debounced draft recovery with explicit Restore/Discard banner in Portfolio Studio Pro and manual edit persistence in AI Handoff Center. | JS syntax check + manual checklist |

## Previous Findings (v3.7.0)
- **F-01–F-05**: Git `core.fsmonitor=false` / `--no-textconv` / `--no-ext-diff`, initial sensitive diff stripping, UNC/device/ADS rejection, unified `_safe_dispatch()` error boundary, and clean portable ZIP packaging (all retained & verified).

## Residual Risks & Limitations
- Heuristic credential detection (`detect_likely_secrets()`) reduces accidental leaks in manually entered prompts but cannot guarantee detection of every secret format.
- Draft recovery is wired into Portfolio Studio Pro and AI Handoff Center; Knowledge Base, Journal, Notes, and AI Workflow completion report editors remain optional future integrations.
- Interactive visual browser verification was not performed in this session (see `RELEASE_CHECKLIST.md`).
