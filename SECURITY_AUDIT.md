# DevDesk v3.7.0 — Security & Reliability Audit

**Date:** 2026-12-20  
**Baseline:** DevDesk v3.6.0 (`main`)  
**Backup Verified:** `data/backups/devdesk-pre-v3.7-backup.db` (`184,320` bytes)

## Findings & Fixes

| ID | Severity | Component | Finding | Fix Implemented | Regression Test |
|---|---|---|---|---|---|
| F-01 | **High** | `backend/code_explorer.py` | `get_git_diff()` did not pass `--no-textconv` or `core.fsmonitor=false`, and did not strip diffs belonging to sensitive files (e.g. accidentally tracked `.env` or `*.key`). | Added `-c core.fsmonitor=false -c core.pager=cat --no-textconv --no-ext-diff` and `_filter_sensitive_diff()` stripping sensitive/excluded file hunks before returning. | `test_git_diff_filters_sensitive_files` |
| F-02 | **High** | `backend/git_service.py` | `_run_git()` did not disable repo-local `core.fsmonitor` or `core.pager` / `gc.auto`, exposing risk on untrusted cloned repositories. | Always passes `-c core.fsmonitor=false -c core.pager=cat -c gc.auto=0` with `shell=False` and timeouts. | Verified via Git tests |
| F-03 | **Medium** | `backend/code_explorer.py` | `_resolve_safe_rel_path()` did not explicitly block Windows Alternate Data Streams (`file.md:stream`) or UNC/device prefixes (`\\server\share`, `\\.\pipe`). | Explicitly rejects `:`, `\\`, and `//` prefixes before segment traversal. | `test_unc_device_and_ads_paths_rejected` |
| F-04 | **Medium** | `backend/server.py` | Certain API handlers called `int()` / `float()` without a unified error boundary, risking uncaught 500s on invalid client inputs. | Added `_safe_dispatch()` returning clean JSON `400` for `(ValueError, TypeError)`, `403` for `SecurityError`, and sanitized `500` without stack traces. | `test_malformed_api_input_returns_clean_400` |
| F-05 | **Low** | Portable Archive | Verified `dist/DevDesk-v3.6.0-portable.zip` contents: 79 files, zero `.db`, `.env`, `.git`, or `__pycache__` entries. | Continued clean packaging in `dist/DevDesk-v3.7.0-portable.zip`. | Automated inspection |

## Residual Risks & Limitations
- Single-instance lock uses a JSON metadata file validated against `/api/health` rather than an OS kernel mutex; adequate for single-user local launches, though simultaneous millisecond-level double-launches could briefly bind a fallback port.
- Heuristic credential detection (`detect_likely_secrets()`) reduces accidental leaks in manually entered prompts but cannot guarantee detection of every secret format.
- Automated tests run in Python `unittest`; interactive visual browser verification was not performed in this session.
