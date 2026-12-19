<div align="center">
  <img src="assets/logo.svg" alt="DevDesk logo" width="68" height="68" />
  <h1>DevDesk</h1>
  <p><strong>Less context switching. More building.</strong></p>
  <p>A local-first developer workspace for Windows that brings repositories, Git activity, AI workflows, knowledge, and system utilities into one place.</p>
  <p>
    <img alt="Release" src="https://img.shields.io/badge/release-v4.0.0-818CF8?style=flat-square" />
    <img alt="Platform" src="https://img.shields.io/badge/platform-Windows-18181B?style=flat-square" />
    <img alt="Python" src="https://img.shields.io/badge/python-3.11%2B-18181B?style=flat-square" />
    <img alt="License" src="https://img.shields.io/badge/license-MIT-34D399?style=flat-square" />
  </p>
  <p>
    <a href="#features">Features</a> &middot;
    <a href="#getting-started">Getting Started</a> &middot;
    <a href="#architecture">Architecture</a> &middot;
    <a href="#documentation">Documentation</a>
  </p>
</div>

<p align="center">
  <img src="docs/screenshots/overview.png" alt="DevDesk Command Center overview" width="100%" />
</p>

## Why DevDesk

Day-to-day development scatters context across terminals, Git clients, scratch notes, task lists, and AI chats. DevDesk pulls those threads together on `127.0.0.1` — no cloud account, no background sync, and no external API dependencies.

Your repositories stay where they are. DevDesk inspects them read-only, stores your workspace state in a local SQLite database, and opens cleanly in your browser or a standalone Windows app window.

<a id="features"></a>

## Product Tour

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/screenshots/projects.png" alt="DevDesk Projects grid" width="100%" />
      <p><strong>Projects</strong><br />Automatic local Git discovery with consistent stack detection, working-tree attention flags, status, and quick actions.</p>
    </td>
    <td width="50%" valign="top">
      <img src="docs/screenshots/code-explorer.png" alt="DevDesk Code Explorer" width="100%" />
      <p><strong>Code Explorer</strong><br />Read-only browsing, bounded project search, filtered Git diffs, safe syntax highlighting, and an explicit AI Context Basket.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/screenshots/ai-workflows.png" alt="DevDesk AI Workflow Center" width="100%" />
      <p><strong>AI Workflow Center</strong><br />Track prompts, handoffs, agent tasks, completion reports, and follow-ups locally. DevDesk never calls external AI APIs.</p>
    </td>
    <td width="50%" valign="top">
      <img src="docs/screenshots/session-planner.png" alt="DevDesk AI Session Planner" width="100%" />
      <p><strong>Session Planner</strong><br />Organize AI-assisted tasks inside a manual time and quota budget with progress tracking and post-task actuals.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/screenshots/activity.png" alt="DevDesk Activity Timeline" width="100%" />
      <p><strong>Activity Timeline</strong><br />A chronological local feed combining commits, completed tasks, focus sessions, journal logs, and workflow milestones.</p>
    </td>
    <td width="50%" valign="top">
      <img src="docs/screenshots/system-monitor.png" alt="DevDesk System Monitor" width="100%" />
      <p><strong>System Monitor</strong><br />Lightweight CPU, memory, disk, optional NVIDIA GPU, battery, and backend process diagnostics with configurable sampling.</p>
    </td>
  </tr>
</table>

<p align="center">
  <img src="docs/screenshots/appearance.png" alt="DevDesk appearance settings" width="88%" />
  <br />
  <sub>Four themes (Obsidian Dark, OLED Black, Warm Light, System), eight accent options, and comfortable or compact density.</sub>
</p>

## Engineering Highlights

- **Zero third-party runtime packages** — Python 3.11+ standard library backend, SQLite persistence, HTML5, CSS3, and vanilla JavaScript ES modules.
- **Local-first & read-only** — Binds exclusively to `127.0.0.1`. Git inspection never mutates repositories, and Command/Snippet vaults are strictly copy-only.
- **Verified baseline** — 41/41 passing automated Python tests and JS syntax checks from the latest local release-candidate run.
- **Desktop ergonomics** — Windows standalone app-window mode, OS-level single-instance locking, protected milestone SQLite backups, and local draft recovery.

<a id="getting-started"></a>

## Getting Started

**Requirements:** Windows 11/10, **Python 3.11+**, and **Git** on `PATH`. GPU metrics in System Monitor optionally use `nvidia-smi`.

### Run from source

```powershell
# Launch and open in your default browser
.\run.bat

# Launch in a standalone Edge/Chrome app window
python -m backend --app

# Headless / custom port
python -m backend --port 4173 --no-browser
```

### Run from portable source archive

1. Extract `DevDesk-v4.0.0-portable.zip` to any folder (paths with spaces and Unicode are supported).
2. Verify integrity against `DevDesk-v4.0.0-portable.zip.sha256` (recommended).
3. Run `run.bat`.

> The portable ZIP is a clean source distribution — **not** a standalone executable. Python 3.11+ must be installed on the machine.

### Optional Windows shortcuts

No administrator privileges or registry edits required:

```powershell
.\tools\create_shortcut.ps1
.\tools\remove_shortcut.ps1
```

<a id="architecture"></a>

## Architecture

```mermaid
flowchart LR
  UI["Frontend (HTML5 / CSS3 / ES Modules)"] <-->|"127.0.0.1 HTTP + CSRF"| API["Python ThreadingHTTPServer"]
  API --> DB[("SQLite (data/devdesk.db)")]
  API --> GIT["Read-only Git CLI"]
  API --> FS["Project-confined Explorer"]
  API --> LOCK["Single-instance Mutex"]
```

All browser-to-backend traffic stays on `127.0.0.1` with `Host`, `Origin`, and CSRF enforcement. See [ARCHITECTURE.md](ARCHITECTURE.md) and [SECURITY.md](SECURITY.md) for module boundaries, migrations, and security controls.

<a id="documentation"></a>

## Documentation

| Document | Purpose |
| --- | --- |
| [USER_GUIDE.md](USER_GUIDE.md) | Everyday workflows, draft recovery, backups, and diagnostics |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Backend modules, schema versions (v1–v5), and process lifecycle |
| [SECURITY.md](SECURITY.md) | Local-first threat model and vulnerability reporting |
| [SECURITY_AUDIT.md](SECURITY_AUDIT.md) | Audit findings, fixes, and residual risks |
| [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) | Current constraints and release-candidate caveats |
| [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) | Release verification and acceptance checklist |
| [CHANGELOG.md](CHANGELOG.md) | Version history through `v4.0.0` |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Local development setup and test commands |

## License

Licensed under the [MIT License](LICENSE).
