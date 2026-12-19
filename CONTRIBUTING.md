# Contributing to DevDesk

Thank you for your interest in contributing to DevDesk!

## Core Principles

- **Zero external runtime dependencies**: Keep the backend on the Python 3.11+ standard library and the frontend on vanilla HTML5, CSS3, and ES modules.
- **Local-first & private**: Never add telemetry, external CDNs, cloud services, or external AI API calls.
- **Security first**: Follow `AGENTS.md` — bind only to `127.0.0.1`, preserve `Host`/`Origin`/`X-DevDesk-CSRF` checks, keep Git strictly read-only, keep Command/Snippet Vaults copy-only, and use parameterized SQLite queries.

## Local Setup & Verification

```powershell
# Run full unit test suite
python -m unittest discover -s tests -v

# Check JavaScript syntax
Get-ChildItem -Recurse frontend\js -Filter *.js | ForEach-Object { node --check $_.FullName }

# Build portable archive & SHA-256
python tools/build_portable.py
```

## Pull Request Checklist

- Include focused tests for bug fixes or behavior changes.
- Verify no databases, backups, credentials, or scratch files are staged.
- Document any residual limitations honestly.
