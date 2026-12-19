# DevDesk User Guide

## Launching DevDesk

- **Normal Windows Launch**: Double-click `run.bat` or run `.\run.bat` from the repository root.
- **Standalone App Window**: Run `python -m backend --app` to open DevDesk in a chromeless Edge/Chrome app window (falls back to default browser).
- **Single-Instance Behavior**: Launching DevDesk a second time for the same data directory reuses the verified running instance instead of starting a duplicate server.

## Core Workflows

### 1. Projects & Intelligence
- DevDesk automatically discovers immediate Git child directories under your configured **Discovery Directory** (default `C:\Projects`).
- Open any project to inspect Git status, tasks, milestones, notes, saved commands, AI project memory, and readiness findings.

### 2. Local Code Explorer
- Browse registered project files strictly read-only.
- Use project-wide literal text search with extension/path filters and cancellation support.
- Inspect staged and unstaged Git diffs. Sensitive files (`.env*`, private keys, credentials) and excluded directories (`node_modules`, `.venv`, `.git`, etc.) are blocked and stripped from diffs.

### 3. AI Workflow Center, Handoffs & Quotas
- DevDesk **never** calls external AI APIs or runs agents automatically.
- Use **AI Workflow Center** to select a project, agent profile, task type, and objective, generate an editable prompt, copy it for external execution, manually update status, import the completion report, and track follow-ups.
- Use **AI Quotas** to manually record remaining percentage/requests/tokens/credits and reset schedules. Estimates derived from manual before/after snapshots are clearly distinguished from entered values.

### 4. Draft Recovery
- Temporary unsaved drafts are stored locally in browser `localStorage` with debounced persistence in:
  - Portfolio Studio Pro
  - AI Handoff Center
  - AI Workflow prompt & completion report editors
  - Knowledge Base
  - Development Journal
  - Project Notes
- Drafts never silently overwrite saved SQLite records — use the **Restore** or **Discard** banner.

### 5. Backups & Diagnostics
- Use **Settings → Backups** to create consistent SQLite backups or export/import JSON snapshots.
- Milestone/pre-version backups are automatically protected from rolling retention pruning.
- Use **Diagnostics** to run SQLite integrity, foreign-key, disk-space, and backup checks and export a redacted diagnostic report.
