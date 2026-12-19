# DevDesk v3.8.0 — Known Limitations

1. **Production Database Migration Pending First Normal Launch**: `data/devdesk.db` remains intentionally untouched at schema v3 (from the last live v3.0.0 launch). Migration v3→v5 is verified on a disposable backup copy and runs automatically on the user's next normal launch (`.\run.bat` or `python -m backend --app`).
2. **Draft Recovery Scope**: Local `localStorage` draft recovery (`frontend/js/drafts.js`) is now wired into Portfolio Studio Pro and AI Handoff Center. Knowledge Base, Journal, Notes, and AI Workflow completion report editors are not yet wired.
3. **Browser Visual Verification**: Automated tests verify backend APIs, DB migrations, concurrent OS mutex locking, security filters, JS syntax, and portable clean launch. Interactive UI verification across all routes and themes requires user browser inspection (`RELEASE_CHECKLIST.md`).
4. **Heuristic Secret Detection**: `detect_likely_secrets()` and sensitive-file exclusions are conservative safeguards and cannot guarantee detection of every secret or custom credential format.
5. **Read-Only Local Tooling**: DevDesk never executes arbitrary shell commands from HTTP requests, never performs network Git operations (`fetch`/`pull`/`push`), and never contacts external AI APIs.
6. **Hardware Monitoring Availability**: GPU utilization/temperature metrics depend on local `nvidia-smi` availability; unavailable metrics display explicit unavailable states.
