# AGENTS.md — DevDesk Repository Guide

## Architecture
- **Backend (`backend/`)**: Zero-dependency Python 3.11+ standard library (`http.server.ThreadingHTTPServer`, `sqlite3`, `subprocess` with `shell=False` and timeouts).
- **Frontend (`frontend/`)**: Vanilla HTML5, centralized CSS3 design tokens (`styles/tokens.css`, `layout.css`, `components.css`, `views.css`), ES modules (`js/*.js`, `js/views/*.js`).
- **Assets (`assets/`)**: Original vector `logo.svg` and `favicon.svg`.
- **Tests (`tests/`)**: Python `unittest` suite (`python -m unittest discover -s tests -v`).

## Key Rules
- Bind exclusively to `127.0.0.1`.
- Never add permissive CORS headers; preserve `Host`, `Origin`, and `X-DevDesk-CSRF` checks.
- Keep Git CLI operations strictly read-only (never auto-fetch, pull, push, commit, stash, checkout, or reset).
- Keep Command Vault copy-only (never execute arbitrary shell commands from HTTP requests).
- Validate all filesystem paths and exclude sensitive files (`.env*`, keys, credentials, `.git`, `node_modules`, `.venv`, `build`, `dist`, binaries) in AI context generation.
- Use parameterized SQLite queries everywhere.
