# Changelog

## v4.0.0 — 2026-12-20

### P0 Fixes
- **Dynamic Sidebar Version** (`frontend/index.html`, `frontend/js/app.js`): Replaced stale hardcoded `3.2` badge with dynamic `#sidebarVersionPill` populated from `/api/bootstrap` (`state.app.version`), ensuring consistent version display everywhere.
- **Single-Pass Safe Syntax Highlighter** (`frontend/js/ui.js`, `frontend/js/views/code_explorer.js`, `frontend/js/views/snippets.js`): Replaced sequential HTML regex replacements (which caused `var(--success)">` markup corruption in rendered JS imports) with single-pass `highlightCodeTokens()` that scans raw source text once and HTML-escapes every token individually.
- **Consistent Technology Detection** (`backend/server.py`): Added `backfill_missing_stacks()` on `DevDeskServer` so legacy projects with empty stored `languages` (including DevDesk itself) are automatically populated via `detect_stack()` without overwriting manually configured values.
- **Compact Markdown Preview Spacing** (`frontend/js/ui.js`, `frontend/js/views/portfolio.js`): Removed literal `\n` joins between block HTML tags in `renderSafeMarkdown()`, added proper `<ul>`/`<li>`/`<p>`/`<hr>` elements with tight margins, and set `white-space:normal` on `#psPreview`.

### P1 Refinements & Release Readiness
- **AI Quotas** (`frontend/js/views/ai_quotas.js`): Exposed quota unit types (`percent`, `requests`, `tokens`, `credits`, `custom`), structured reset schedule dropdown (`Daily`/`Weekly`/`Monthly`/`Custom`), and configurable warning threshold.
- **Portfolio Studio** (`frontend/js/views/portfolio.js`): Added regenerate confirmation when unsaved edits exist and improved preview scrolling.
- **GitHub README & CI**: Rewrote `README.md` as a concise, restrained open-source landing page with centered branding, Mermaid architecture diagram, and honest requirements. Added `.github/workflows/ci.yml` (`windows-latest`, least-privilege `contents: read`, no secrets).
- **Portable RC Packaging**: Built `dist/DevDesk-v4.0.0-portable.zip` + SHA-256 sidecar.

## v3.9.0 — 2026-12-20 (Open-Source Release Candidate)

### Fixed
- **Protected Milestone Backup Retention** (`backend/backup.py`, `frontend/js/views/settings.js`): Added `classify_backup()` and `is_protected_backup()`. Automatic retention pruning now deletes **only** rolling backups and never removes `pre-v*`, `milestone`, `protected`, or `baseline` backups. Settings backup rows now display `Protected milestone` vs `Rolling` badges.
- **Git Subprocess Resource Cleanup** (`backend/code_explorer.py`): Added a capped daemon stderr drain thread to prevent pipe deadlocks and closed `proc.stdout`/`proc.stderr` plus reaped child processes in a `finally:` block. Eliminates all `ResourceWarning`s in `get_git_diff()`.
- **Complete Draft Recovery Integration** (`frontend/js/views/ai_workflows.js`, `knowledge.js`, `journal.js`, `notes_tasks.js`): Wired debounced `localStorage` draft recovery with non-destructive Restore/Discard banners into AI Workflow prompt & completion report editors, Knowledge Base, Development Journal, and Project Notes.
- **Outdated Export Filename** (`frontend/js/views/settings.js`): Changed `devdesk-v3.2-export.json` download filename to `devdesk-export.json`.

### Added
- **Open-Source Documentation & GitHub Templates**: Rewrote `README.md`; added `USER_GUIDE.md`, `ARCHITECTURE.md`, `CONTRIBUTING.md`, `SECURITY.md`, `.github/ISSUE_TEMPLATE/bug_report.md`, `.github/ISSUE_TEMPLATE/feature_request.md`, and `.github/pull_request_template.md`.
- **Portable RC Checksum** (`tools/build_portable.py`): Includes updated docs and generates `dist/DevDesk-v3.9.0-portable.zip.sha256`.

## v3.8.0 — 2026-12-20

### Release Blocker Resolution
- **Atomic OS-Level Single-Instance Lock** (`backend/instance.py`, `backend/__main__.py`, `backend/server.py`): Added `SingleInstanceLock` using Windows Named Mutex (`Local\DevDesk_<sha256>`) via `ctypes` kernel32 (with POSIX `fcntl.flock` fallback) scoped to the resolved data directory. `/api/health` now exposes per-instance `instance_nonce` and `data_dir_hash`; reusing an existing instance requires constant-time nonce & hash verification instead of trusting `app == "DevDesk"` alone.
- **Git Diff Hardening & Bounded Collection** (`backend/code_explorer.py`): Hardened `_filter_sensitive_diff()` to strip renamed-from-sensitive files (`rename from`/`rename to`/`copy from`/`copy to`), C-quoted Git paths, and excluded parent directories. Replaced unbounded `capture_output=True` in `get_git_diff()` with bounded streaming `Popen` collection and added `-c core.quotepath=false -c diff.external=`.
- **HTTP Request Read Timeout** (`backend/server.py`): Set `DevDeskHandler.timeout = 15` to prevent stalled loopback connections from holding threads indefinitely.
- **Double-Read Fix on Error Responses** (`backend/server.py`): Tracked `self._body_read` per request so `_send_error_json()` never re-drains already-consumed request bodies (eliminating hang / `WinError 10053` on `400` responses).
- **Draft Recovery Integration** (`frontend/js/views/portfolio.js`, `frontend/js/views/ai_handoff.js`): Wired `saveDraft`, `loadDraft`, and `clearDraft` into Portfolio Studio Pro (with non-destructive Restore/Discard recovery banner) and AI Handoff Center manual prompt edits.
- **Release Acceptance Checklist**: Added `RELEASE_CHECKLIST.md`. Verified disposable v3→v5 migration against backup copy of `data/devdesk.db` and clean portable launch from a path containing spaces and Unicode (`DevDesk Portable Tést 3.8`).

## v3.7.0 — 2026-12-20

### Security & Reliability Hardening
- **Git subprocess hardening** (`backend/git_service.py`, `backend/code_explorer.py`): Added `-c core.fsmonitor=false -c core.pager=cat -c gc.auto=0` and `--no-textconv --no-ext-diff` to prevent untrusted repository configs from executing external monitors/filters during read-only inspection.
- **Sensitive Git diff filtering** (`backend/code_explorer.py`): `_filter_sensitive_diff()` strips unified diff sections for sensitive/excluded files (`.env*`, `*.key`, credentials, etc.).
- **Windows UNC / device / ADS path blocking** (`backend/code_explorer.py`): Explicitly rejects `\\`, `//`, and `:` (drive prefixes & Alternate Data Streams) in Code Explorer paths.
- **Unified API error boundary** (`backend/server.py`): `_safe_dispatch()` maps invalid parameters to clean JSON `400`, `SecurityError` to `403`, and unexpected errors to sanitized `500` without leaking stack traces.
- **Audit Documentation**: Added `SECURITY_AUDIT.md` and `KNOWN_LIMITATIONS.md`.

## v3.6.0 — 2026-12-20

### Added
- **Single-Instance Windows Desktop Integration** (`backend/instance.py`, `backend/__main__.py`): Verifies existing DevDesk instances via `/api/health`, reuses active endpoints safely, recovers cleanly from stale lock metadata, and waits for server readiness before opening the browser/app window.
- **Optional User-Controlled Shortcuts** (`tools/create_shortcut.ps1`, `tools/remove_shortcut.ps1`): Creates/removes Desktop and Start Menu shortcuts with no admin privileges or registry changes.
- **Workspace Session & Draft Recovery** (`frontend/js/drafts.js`, `frontend/js/app.js`): Persists last visited route (honoring `startup_mode`: `restore` / `overview`) and provides reusable debounced local draft persistence.
- **Diagnostics & Maintenance Center** (`backend/diagnostics.py`, `frontend/js/views/diagnostics.js`): Runs `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, required-file, data-dir, disk-space, and backup availability checks; generates a redacted local diagnostic report; provides backup verification, cache clearing, open-data-dir, and session-reset controls.

## v3.5.0 — 2026-12-20

### Added
- **Portfolio Studio Pro** (`backend/studio.py`, `frontend/js/views/portfolio.js`): 12 deterministic offline document templates, split-pane Markdown editor & safe live preview, char/approx token counters, persistent drafts (`portfolio_drafts`), export `.md`, and transparent readiness checklist.
- **Unified Developer Activity Timeline** (`backend/activity.py`, `frontend/js/views/activity.js`): Deduplicated chronological feed across Git commits, completed tasks, focus sessions, AI workflows/handoffs, journal entries, knowledge entries, and portfolio drafts with date/project/type filters, search, heatmap, and copyable review summary.
- **Advanced Developer Analytics** (`frontend/js/views/analytics.js`): Extended with AI workflow/agent-task breakdowns, Knowledge Base/Snippet/Draft distributions, overdue task counts, and compact bar visualizations using real local data only.
- **Schema Migration v5** (`backend/migrations.py`): Adds `portfolio_drafts`, included in `export_data()` and `universal_search()`.

## v3.4.0 — 2026-12-20

### Added
- **Project Intelligence Center** (`backend/project_intel.py`, `frontend/js/views/intelligence.js`): Bounded read-only inspection reporting source file count, approx LOC, docs/README/LICENSE/AGENTS.md/tests/manifests/lockfiles, Git state/divergence, DevDesk tasks/milestones, and deterministic actionable recommendations (cached with explicit refresh).
- **Local Code Explorer** (`backend/code_explorer.py`, `frontend/js/views/code_explorer.js`): Strictly read-only, project-root-confined lazy-loaded file tree, line-numbered safe syntax-highlighted source viewer, word wrap, Markdown preview, bounded literal project-wide text search, and read-only staged/unstaged Git diff viewer.
- **AI Context Basket Integration**: Explicitly collect files or Git diffs inside Code Explorer with live char/approx token budget meter, truncation indicator, copy, and one-click save as linked AI Workflow.

### Security
- Blocks path traversal, absolute path injection, null bytes, symlinks/junctions/reparse points, sensitive files (`.env*`, keys, credentials, `.git`, `.db`, `.log`), oversized files (`> 512 KB`), and binary previews.

## v3.3.0 — 2026-12-20

### Added
- **Unified AI Workflow Center** (`backend/ai_center.py`, `frontend/js/views/ai_workflows.js`): Guided end-to-end loop linking Projects, Agent Profiles, auto-generated Prompts, Handoff snapshots, Agent Tasks, manual Quota before/after readings (with calculated consumption delta), sanitized completion report import, verified results, and follow-up workflow chains.
- **Advanced Manual AI Quota Management** (`frontend/js/views/ai_quotas.js`): Custom units, historical snapshot deltas (`avg_snapshot_delta_pct`), and estimated remaining tasks clearly labeled as estimates based on manual snapshots.
- **AI Development Session Planner** (`frontend/js/views/ai_planner.js`): Manual quota & time budget planning with ordered tasks, live remaining budget calculations, budget overrun warnings, completion recording (actual quota/duration), and quick links to the Workflow Center.
- **Schema Migration v4** (`backend/migrations.py`): Adds `ai_workflows`, `ai_session_plans`, `ai_plan_tasks`, and `custom_unit`/`est_per_task` on `ai_quotas`. Included in `export_data()` and `universal_search()`.

## v3.2.1 — 2026-12-20

### Structural Redesign
- **Overview Command Center** (`frontend/js/views/overview.js`): Rebuilt as a 3-tier compact bento layout (command header, 5-up metric strip, asymmetric Continue Working + Attention + Commit chart + Tasks/Milestones + AI Workflows/Quotas/Reset countdowns + Recent Commits + Knowledge & Quick Workspace Launcher). Added `recent_knowledge` and `workspaces_summary` to `/api/dashboard`.
- **Application Shell & Navigation** (`frontend/js/app.js`, `frontend/index.html`, `frontend/styles/layout.css`): Refined active nav indicator with subtle bordered accent pill, added version pill (`3.2`), enhanced `aria-label` / `aria-current="page"` / `title` tooltips across collapsed icon-rail mode.
- **Projects & Project Detail** (`frontend/js/views/projects.js`, `frontend/js/views/project_detail.js`): Added deterministic top color accent stripe, description excerpt, status pill, milestone count, and inline quick-action buttons (`Explorer`, `PowerShell`, `AI Handoff`) on project cards. Upgraded Project Detail with a structured avatar header card and 5-item quick-stats strip.
- **Portable Distribution**: Rebuilt `dist/DevDesk-v3.2.1-portable.zip`.

## v3.2.0 — 2026-12-20

### Design & UX Overhaul
- **Refined Design Tokens** (`frontend/styles/tokens.css`, `components.css`, `views.css`): Layered obsidian (`#08080A` / `#0D0D11` / `#111116` / `#191922`), OLED black (`#000000`), and warm light (`#F5F4F0`) surfaces with subtle inset specular highlights (`--surface-highlight`), `--info` semantic token, tighter tracking, crisp focus rings, and expanded compact density rules.
- **Categorized Settings Workspace** (`frontend/js/views/settings.js`): Redesigned into a sticky two-column categorized layout (`Appearance`, `General & Workspace`, `Dashboard`, `Focus & Timers`, `Performance`, `Data & Backups`, `Keyboard Shortcuts`, `Privacy & Security`, `About`) where every visible control persists to SQLite.
- **Snippet Vault Line Numbers** (`frontend/js/views/snippets.js`): Added aligned CSS counter line-number gutters and refined code presentation while keeping highlighting XSS-safe.
- **Kanban Visual Polish** (`frontend/js/views/notes_tasks.js`): Added status-colored column indicator dots and `.drag-over` drop-zone highlights alongside accessible `<select>` controls.
- **Portable Distribution**: Rebuilt `dist/DevDesk-v3.2.0-portable.zip` (personal-data-free).

## v3.1.0 — 2026-12-20

### Fixed
- **Windows loopback 403 reset (`WinError 10053`)**: `_send_error_json()` now drains small unread request bodies before responding so CSRF/origin rejections cleanly return HTTP 403 instead of aborting the socket.
- **Full v3 backup/export coverage**: `Database.export_data()` now exports every v3 table (`agent_profiles`, `agent_tasks`, `ai_quotas`, `ai_quota_snapshots`, `knowledge_entries`, `snippets`, `journal_entries`, `workspaces`).
- **Universal search coverage (`Ctrl+K`)**: Extended `universal_search()` and `palette.js` icon mapping to search across all v3 tables (agents, agent tasks, quotas, knowledge base, snippets, journal, workspaces).
- **PowerShell launcher hardening**: Added `-NoProfile` to `powershell.exe` launch arguments so untrusted profile scripts are not implicitly executed.

### Added
- **5-Column Kanban Board & Milestone Roadmap** (`frontend/js/views/notes_tasks.js`): Backlog / To Do / In Progress / Review / Completed columns with accessible `<select>` status controls (no drag-and-drop required) plus optional drag-and-drop, filters, and a visual milestone roadmap view.
- **Portable Distribution Builder** (`tools/build_portable.py`): Packages a clean, personal-data-free `dist/DevDesk-v3.1.0-portable.zip`.
- **GitHub Release Docs**: Added `CONTRIBUTING.md` and `SECURITY.md`.

## v3.0.0 — 2026-12-20

### Added
- **Versioned SQLite Migration v3** (`backend/migrations.py`): Adds `agent_profiles` (7 seeded built-ins), `agent_tasks`, `ai_quotas`, `ai_quota_snapshots`, `knowledge_entries`, `snippets`, `journal_entries`, `workspaces`, Kanban `board_status` on `tasks`, and `start_date`/`completed_date` on `milestones`.
- **AI Agent Management Center** (`frontend/js/views/ai_agents.js`): Configurable profiles (Google Antigravity, Hermes Agent, ChatGPT, Claude, Codex, Gemini, Generic) and manual user-controlled Agent Task Tracker.
- **AI Usage & Quota Tracker** (`frontend/js/views/ai_quotas.js`): 100% manual quota tracking, remaining progress bars, reset countdowns, low-quota alerts, and usage snapshots.
- **Developer Knowledge Base** (`frontend/js/views/knowledge.js`): Categories, tags, pinned entries, safe Markdown preview, search, and copy.
- **Developer Snippet Vault** (`frontend/js/views/snippets.js`): Copy-only code snippet library supporting 14 languages with safe lightweight local syntax highlighting.
- **Development Journal** (`frontend/js/views/journal.js`): Daily logs, tags, search, and deterministic weekly progress summary export.
- **Safe Workspace Launcher** (`backend/launcher.py`, `frontend/js/views/launcher.js`): Allowlisted Explorer, PowerShell, and detected editor launch profiles.
- **Environment Inspector** (`backend/env_inspector.py`, `frontend/js/views/environment.js`): Read-only PATH tool inspection (16 tools) with bounded timeouts and caching.
- **Dependency Intelligence** (`backend/deps_inspector.py`, `frontend/js/views/dependencies.js`): Static manifest and lockfile parsing (`requirements.txt`, `pyproject.toml` via stdlib `tomllib`, `package.json`, `Cargo.toml`, `pubspec.yaml`, Gradle).
- **Kanban Backend Support**: `board_status` (`backlog`, `todo`, `in_progress`, `review`, `completed`) on tasks.

### Performance
- **Non-blocking GPU sampling**: Moved `nvidia-smi` polling into a background daemon thread so `/api/system` returns cached GPU metrics immediately without blocking the HTTP server.

## v2.1.0 — 2026-12-20

### Fixed
- **Language detection for nested repos**: `detect_stack()` now performs a bounded 2-level scan of source directories (skipping `.git`, `node_modules`, `.venv`, `build`, `dist`, `data`), accurately detecting Python, JavaScript, and HTML/CSS for projects like DevDesk itself.
- **`DevDesk RAM: —` in System Monitor**: Fixed 64-bit Windows `HANDLE` truncation by setting explicit `wintypes.HANDLE` `argtypes`/`restype` and preferring `K32GetProcessMemoryInfo`. Added DevDesk CPU% and GPU temperature.
- **Commit chart timezone date boundary**: Switched dashboard, Git heatmap, and analytics day bucketing from UTC (`timezone.utc`) to local calendar dates so commits made after midnight local time (e.g., `02:15 IST` Dec 20) appear on Dec 20 instead of Dec 19.

### Added
- **Design System & Shell**: Comfortable / Compact density mode (`[data-density="compact"]`), collapsible sidebar navigation groups, keyboard shortcuts reference modal (`?` / `Ctrl+/`), `Alt+1..4` quick navigation, and deterministic colored project avatars.
- **Overview Dashboard**: Local calendar date heading, 7d / 14d / 30d commit range toggle, recent AI handoffs widget, upcoming milestones widget, widget ordering support, and lightweight cached system overview.
- **Projects**: `Rescan Stacks` button to refresh detected languages/frameworks on existing entries.
- **AI Handoff Center**: Resizable split-pane layout, editable raw prompt editor, safely rendered Markdown preview toggle, fullscreen editor mode, local draft persistence, searchable handoff history, and conservative local heuristic warnings for likely credentials.
- **Focus Mode**: Animated SVG circular countdown ring, 15/25/50/90m presets, distraction-free fullscreen mode, optional Web Audio completion chime, and cancel control.
- **System Monitor**: SVG sparkline charts for CPU/RAM/GPU, GPU temperature badge, configurable sampling interval (`2s`/`3s`/`5s`/`10s`), and hardware summary card.
- **Portfolio Studio**: Transparent readiness checklist count and progress bar percentage.
- **Desktop Launch Mode**: Optional `--app` flag in `python -m backend --app` to launch in a standalone Edge/Chrome app window with automatic fallback.

## v2.0.0 — 2026-12-20

### Added
- **Versioned SQLite Migrations** (`backend/migrations.py`): Transactional schema migrations preserving all v1.0.0 data.
- **AI Agent Handoff Center** (`backend/handoff.py`, `frontend/js/views/ai_handoff.js`): Configurable agent profiles (Antigravity, Hermes, ChatGPT, Generic), 11 handoff types, structured project memory, deterministic compression modes (`concise`, `standard`, `detailed`, `custom`), saved templates, handoff history, and manual agent report import.
- **Project Intelligence & Milestones** (`backend/intelligence.py`): Build systems, package managers, README/LICENSE/tests/AGENTS.md presence checks, extended metadata (status, priority, tags), structured AI memory, and task-linked milestones with calculated progress.
- **Git Intelligence**: 90-day local commit heatmap, local branch listing, inactivity duration, and status filtering (still strictly read-only).
- **Focus Mode**: Explicit timestamp-based work sessions (stopwatch, focus timer, break timer), pause/resume/finish, history, daily/weekly totals, and per-project time tracking.
- **Universal Workspace Search**: Searches projects, notes, tasks, commands, milestones, and handoff history via `Ctrl+K`.
- **Developer Storage Intelligence** (`backend/storage.py`): Read-only background artifact scanner avoiding symlinks/junctions/reparse points and double-counting, with cancellation and progress reporting.
- **Lightweight System Monitor** (`backend/sysmon.py`): Real CPU, RAM, disk, battery, uptime, DevDesk process memory, and optional `nvidia-smi` GPU telemetry.
- **Portfolio Studio**: Transparent readiness checklist and 6 deterministic copy/export templates.
- **Analytics & Reporting**: Real local data breakdowns for status, languages, 30-day commit trends, tasks, focus, and milestone progress.
- **Backup & Restore** (`backend/backup.py`): Online SQLite backup, bounded retention, versioned JSON export, validated import preview, explicit confirmation, and automatic pre-restore backup.
- **Bounded Background Job Manager** (`backend/jobs.py`): Deduplicated concurrent background jobs with progress and cancellation.
- **Shell Upgrades**: Grouped sidebar navigation, Quick-Create menu, Notification Center popover, live Focus session pill, and customizable dashboard widgets.

### Security
- Preserved localhost-only binding, strict `Host`/`Origin`/`X-DevDesk-CSRF` checks, CSP, safe `shell=False` subprocesses, parameterized SQLite queries, and strict sensitive-file exclusions.
- Added safe minimal Markdown renderer and `allowed_roots` validation for `/api/storage/open`.
- Blocked symlink/junction/reparse-point traversal during storage scans.

## v1.0.0 — 2026-12-20
- Initial local developer workspace MVP.
