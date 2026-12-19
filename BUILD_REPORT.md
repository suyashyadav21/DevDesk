# DevDesk v3.8.0 — Build & Verification Report

**Version:** `3.8.0`  
**Schema Version:** `5` (migrations 1–5)  
**Date:** 2026-12-20  
**Portable Archive:** `dist/DevDesk-v3.8.0-portable.zip` (**79 files, 228,045 bytes**)

## Verification Summary
- **Production DB inspection & disposable migration**: `data/devdesk.db` confirmed untouched at schema v3 (21 tables, `integrity_check: ok`, `foreign_key_check: []`). Consistent backup created at `data/backups/devdesk-pre-v38-20261219T214654Z.db` (`184,320` bytes). Disposable copy migrated cleanly v3→v5 (25 tables, all original rows preserved, `settings` 15→16 with new `startup_mode` default, reopen & idempotence verified).
- **Automated Python test suite**: **35/35 passed in 47.296s** (`OK`), including real concurrent-process Windows Named Mutex test (`test_concurrent_single_instance_mutex_windows`), nonce ownership check (`test_nonce_ownership_rejects_generic_health`), renamed/quoted sensitive diff filtering (`test_git_diff_blocks_renamed_and_quoted_sensitive_files`), and HTTP timeout / malformed `Content-Length` check (`test_http_request_timeout_and_bad_content_length`).
- **JavaScript syntax validation**: `node --check` passed on all ES modules under `frontend/js/`.
- **Portable clean launch**: Verified clean extraction to a temp folder containing spaces and Unicode (`DevDesk Portable Tést 3.8`) with zero flagged sensitive/temp files (`flagged: []`), fresh schema v5 DB initialization, and live `/api/health` + `index.html` responses.
- **Browser visual verification**: Pending user acceptance (see `RELEASE_CHECKLIST.md`).
