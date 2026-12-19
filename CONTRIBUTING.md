# Contributing to DevDesk

DevDesk intentionally keeps zero external runtime dependencies and runs locally on Windows 11 using the Python 3.11+ standard library, SQLite, HTML5, CSS3, and vanilla JavaScript ES modules.

## Local Development
1. Launch with `run.bat` (or `python -m backend --no-browser`).
2. Run tests before committing: `python -m unittest discover -s tests -v`.
3. Keep all SQLite queries parameterized and all Git CLI calls read-only with `shell=False` and timeouts.
4. Preserve `127.0.0.1` binding, `Host`/`Origin`/`X-DevDesk-CSRF` checks, and HTML escaping.
5. Never commit personal data (`data/`, `*.db`, `backups/`, `.env*`).
