# DevDesk Architecture

## High-Level Stack

- **Backend (`backend/`)**: Zero-dependency Python 3.11+ standard library (`http.server.ThreadingHTTPServer`, `sqlite3`, `subprocess` with `shell=False`, `ctypes` for Windows Named Mutex).
- **Frontend (`frontend/`)**: Vanilla HTML5, centralized CSS3 design tokens (`styles/tokens.css`, `layout.css`, `components.css`, `views.css`), ES modules (`js/*.js`, `js/views/*.js`).
- **Assets (`assets/`)**: Original vector `logo.svg` and `favicon.svg`.
- **Database (`data/devdesk.db`)**: Local SQLite with transactional, idempotent migrations (`schema_migrations` versions 1–5).

## Backend Modules

| Module | Responsibility |
|---|---|
| `backend/__main__.py` | CLI entry point, single-instance lock acquisition, port selection, readiness wait, browser/app launch |
| `backend/config.py` | Paths, constants, default settings, sensitive/binary/excluded file lists |
| `backend/instance.py` | `SingleInstanceLock` (Windows Named Mutex / POSIX `fcntl.flock`), nonce & data-dir hash verification |
| `backend/server.py` | Loopback `ThreadingHTTPServer`, `Host`/`Origin`/`X-DevDesk-CSRF` guards, `_safe_dispatch()`, socket timeout (`15s`), REST API routing |
| `backend/db.py` & `backend/migrations.py` | Core SQLite repository & versioned migrations v1→v5 |
| `backend/db_v3.py`, `backend/ai_center.py`, `backend/studio.py` | V3 OS modules, AI Workflows/Quotas/Planner, Portfolio Studio Pro |
| `backend/git_service.py` | Strictly read-only Git CLI helpers with `core.fsmonitor=false`, `core.pager=cat`, `gc.auto=0` |
| `backend/code_explorer.py` | Hardened read-only tree/file/search/diff explorer with bounded streaming diff collection and sensitive diff filtering |
| `backend/backup.py` | Online SQLite backup, milestone vs rolling retention classification, JSON export/import validation |
| `backend/diagnostics.py` | Bounded local health checks and redacted diagnostic reports |
| `backend/security.py` | Loopback, Origin, Host, CSRF, path containment, remote URL credential redaction, secret heuristic |

## Database Schema Versions

1. **v1**: Baseline MVP (`projects`, `tasks`, `commands`, `settings`).
2. **v2**: Milestones, notes, work sessions, handoff history/templates, storage scans, notifications.
3. **v3**: Agent profiles/tasks, AI quotas & snapshots, knowledge base, snippets, journal, workspaces, portfolio profiles.
4. **v4**: `ai_workflows`, `ai_session_plans`, `ai_plan_tasks`.
5. **v5**: `portfolio_drafts`.

## Application Lifecycle & Locking

1. Process computes `data_dir_hash = sha256(resolved_data_dir)[:24]`.
2. Acquires `SingleInstanceLock` (`Local\DevDesk_<hash>` mutex on Windows, `fcntl.flock` on POSIX).
3. If already held, polls `devdesk.instance.json` and verifies `/api/health` matches both `instance_nonce` and `data_dir_hash` via `hmac.compare_digest` before reusing the running instance.
4. Otherwise binds `127.0.0.1` (auto-selecting an open port), writes atomic instance metadata, runs initial discovery if empty, serves until shutdown, then removes metadata and releases the mutex.

## Security Boundaries

- **Network**: Strictly `127.0.0.1`; no permissive CORS headers; `Host`/`Origin`/`X-DevDesk-CSRF` enforced.
- **Filesystem**: Project root containment checks reject `..`, UNC (`\\`), device (`//`), drive/ADS (`:`), symlinks, and Windows junctions/reparse points.
- **Subprocess**: No arbitrary shell execution from HTTP; fixed argument arrays with `shell=False` and timeouts.
- **Frontend**: `escapeHtml()` and `renderSafeMarkdown()` escape untrusted text before DOM insertion.
