# Known Limitations

- **Local-only read-only Git**: Ahead/behind counts reflect locally known upstream references only; DevDesk never auto-fetches or mutates external repositories.
- **No external AI integrations**: All AI Handoff prompts, Workflow tracking, Quotas, and Session Planning operate 100% locally and manually without API keys or live provider synchronization.
- **Browser-based desktop mode**: `python -m backend --app` opens Edge/Chrome in `--app` mode with browser fallback; Python 3.11+ is still required (not a compiled native executable).
- **Heuristic exclusions**: Sensitive file exclusions and secret-warning regexes reduce risk but cannot guarantee detection of every custom secret format.
- **No interactive browser screenshots**: Visual verification across themes was not executed automatically in the build sandbox.
