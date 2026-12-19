# DevDesk

**Local-first personal developer operating center.** Manage local Git projects, tasks, Kanban boards, roadmaps, focus sessions, AI agent handoffs & workflows, manual AI quota tracking, local code exploration, knowledge base, snippets, development journal, portfolio drafts, and system diagnostics — all from a lightweight, zero-dependency Python & Vanilla JS web application bound strictly to `127.0.0.1`.

- **Version:** `3.9.0` (Release Candidate — pending manual browser acceptance before v4.0 stable)
- **License:** [MIT](LICENSE)
- **Runtime Dependencies:** None (Python 3.11+ standard library, SQLite, HTML5, CSS3, Vanilla JS ES modules)

## Screenshots

*Genuine screenshots will be added here after manual browser acceptance testing:*

- `docs/screenshots/overview.png` — Developer Command Center Overview *(pending)*
- `docs/screenshots/code-explorer.png` — Read-only Local Code Explorer & Git Diff *(pending)*
- `docs/screenshots/ai-workflows.png` — Unified AI Workflow Center *(pending)*
- `docs/screenshots/portfolio.png` — Portfolio Studio Pro *(pending)*

## Key Features

- **Developer Command Center (Overview)** — Compact bento dashboard with real local data, customizable widget visibility/order, Continue Working, Git attention, active tasks, focus summary, and cached system health.
- **Project Discovery & Intelligence** — Auto-discovers Git repositories under your discovery directory, detects languages/frameworks, tracks status/priority/milestones, and produces deterministic readiness checklists.
- **Read-Only Git Activity & Local Code Explorer** — Inspect branches, commit timelines, ahead/behind counts (locally known upstream refs only), lazy directory tree, syntax-highlighted source viewer, bounded project-wide search, and filtered staged/unstaged diffs.
- **AI Workflow Center, Handoff Center, Agents, Quotas & Session Planner** — Guided offline workflow loop (Project → Prompt → Handoff → Agent Task → Report → Follow-up), manual quota tracking with snapshots & reset countdowns, and local session budget planning. Never contacts external AI APIs.
- **Knowledge Base, Command Vault & Snippet Vault** — Searchable technical notes with safe Markdown preview and copy-only commands/snippets (never executes stored commands).
- **Tasks, Kanban, Roadmap, Focus Mode & Journal** — Accessible Kanban board with optional drag-and-drop, milestone roadmap, timestamp-based Focus timer, and daily engineering journal.
- **Portfolio Studio Pro & Unified Activity Timeline** — 12 deterministic offline document templates with split-pane editor, live safe preview, persistent drafts, and deduplicated activity timeline.
- **Diagnostics, Backup & Recovery** — SQLite integrity/FK checks, redacted diagnostic reports, online SQLite backups with protected milestone retention, JSON export/import, and local draft recovery.

## Privacy & Security Model

- Binds exclusively to **`127.0.0.1`** with strict `Host`, `Origin`, and `X-DevDesk-CSRF` checks.
- No telemetry, no cloud services, no external CDNs, no external AI APIs, no credentials stored.
- Git CLI calls are **strictly read-only** (`shell=False`, timeouts, `core.fsmonitor=false`, `core.pager=cat`, `gc.auto=0`, `--no-ext-diff`, `--no-textconv`, `diff.external=`, `core.quotepath=false`).
- Code Explorer blocks path traversal, UNC/device paths, Alternate Data Streams, symlinks, Windows junctions/reparse points, binary files, oversized files, and sensitive files (`.env*`, keys, credentials).
- Single-instance protection uses a **Windows Named Mutex** (`Local\DevDesk_<sha256>`) via `ctypes` `kernel32` (with POSIX `fcntl.flock` fallback) plus per-instance `instance_nonce` verification.
- See [SECURITY.md](SECURITY.md) and [SECURITY_AUDIT.md](SECURITY_AUDIT.md) for full details.

## System Requirements

- **OS:** Windows 11 / 10 (primary target; Python backend also runs on POSIX with `fcntl.flock` fallback)
- **Python:** 3.11 or newer (required; portable ZIP is **not** a standalone `.exe`)
- **Git CLI:** Installed and available on `PATH`

## Quick Start

```powershell
# Launch directly (recommended on Windows)
.\run.bat

# Or launch via Python in standalone Edge/Chrome app mode
python -m backend --app

# Or headless / custom port
python -m backend --port 4173 --no-browser
```

### Optional Desktop & Start Menu Shortcuts

No administrator privileges or registry modifications required:

```powershell
.\tools\create_shortcut.ps1
.\tools\remove_shortcut.ps1
```

### Portable Distribution

1. Download or build `dist/DevDesk-v3.9.0-portable.zip` (verify using `.sha256` sidecar).
2. Extract to any folder (paths with spaces and Unicode characters are supported).
3. Ensure Python 3.11+ is installed, then run `run.bat`.

## Architecture Overview

See [ARCHITECTURE.md](ARCHITECTURE.md) for module responsibilities, API routes, database schema (v1–v5), single-instance lifecycle, and security boundaries.

## Development & Testing

```powershell
# Run full Python unittest suite
python -m unittest discover -s tests -v

# Validate all JavaScript ES modules
Get-ChildItem -Recurse frontend\js -Filter *.js | ForEach-Object { node --check $_.FullName }

# Build portable release archive + SHA-256 checksum
python tools/build_portable.py
```

## Backup & Recovery

- DevDesk stores all data in `data/devdesk.db` (overridable via `DEVDESK_DB_PATH`).
- Online SQLite backups are stored in `data/backups/`.
- Backups tagged with `pre-v`, `milestone`, `protected`, or `baseline` are **protected milestone backups** and are never removed by automatic rolling retention.
- Manual deletion requires explicit user confirmation.

## Known Limitations

See [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) and [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md).

## Contributing & License

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md). Licensed under the [MIT License](LICENSE).
