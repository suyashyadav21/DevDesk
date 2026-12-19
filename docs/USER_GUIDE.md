# DevDesk User Guide

## Launching
Double-click `run.bat` in `C:\Projects\DevDesk` (or run `python -m backend --no-browser`).

## Key Workflows
- **Overview**: Personalized bento dashboard with widget toggles in Settings.
- **Universal Search (`Ctrl+K`)**: Search across projects, notes, tasks, commands, milestones, handoff history, and navigation actions.
- **Projects**: Click a project to access Overview, Intelligence & AI Memory, Git, Milestones, Tasks, Notes, Commands, and Work Sessions.
- **AI Handoff Center**: Pick a target project, agent profile, handoff type, and compression mode (`concise`, `standard`, `detailed`, `custom`). Save snapshots to history and record external agent completion reports manually.
- **Focus Mode**: Start a Stopwatch, Focus, or Break session tied to a project. Active sessions persist across browser reloads and restarts.
- **Storage Intelligence**: Run a read-only background scan of registered project directories to inspect large artifact folders (`node_modules`, `.venv`, `target`, `build`, etc.).
- **Portfolio Studio**: Review transparent readiness checklists and generate editable Markdown templates from verified inputs.
- **Backups**: Create manual SQLite backups or export/import versioned JSON backups in Settings. Restoring always creates an automatic pre-restore SQLite backup first.
