# DevDesk v3.9.0 — Known Limitations

1. **Production Database Migration Pending First Normal Launch**: `data/devdesk.db` remains intentionally untouched at schema v3 (from the last live v3.0.0 launch). Migration v3→v5 is verified both on a disposable copy and via clean portable RC launch; it runs automatically on the next normal launch (`.\run.bat` or `python -m backend --app`).
2. **Browser Visual Verification**: Automated tests verify backend APIs, DB migrations, protected backup retention, concurrent OS mutex locking, subprocess pipe cleanup, security filters, JS syntax, and portable clean launch. Interactive UI verification across all routes and themes requires user browser inspection ([RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md)) before tagging v4.0 stable.
3. **Not a Standalone Executable**: The portable ZIP requires Python 3.11+ installed on the host machine.
4. **Heuristic Secret Detection**: `detect_likely_secrets()` and sensitive-file exclusions are conservative safeguards and cannot guarantee detection of every secret or custom credential format.
5. **Previously Deleted Backup**: `devdesk-pre-v3-backup.db` was removed by v3.0–v3.8 rolling retention prior to the v3.9.0 `classify_backup()` fix and was not recoverable from an alternate backup path. All remaining `pre-v*` and future milestone backups are now protected.
6. **Hardware Monitoring Availability**: GPU utilization/temperature metrics depend on local `nvidia-smi` availability; unavailable metrics display explicit unavailable states.
