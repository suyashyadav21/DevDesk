# DevDesk v2.0 — Local Developer Operating Center

DevDesk is a fast, local-first developer productivity workspace for Windows. It runs entirely on the Python 3.12 standard library, SQLite, HTML5, CSS3, and vanilla JavaScript ES modules — with zero external dependencies, zero build pipelines, and zero telemetry.

See [CHANGELOG.md](CHANGELOG.md) and `docs/` ([ARCHITECTURE.md](docs/ARCHITECTURE.md), [DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md), [USER_GUIDE.md](docs/USER_GUIDE.md), [SECURITY.md](docs/SECURITY.md)) for full details.

## Features

- **Overview Dashboard**: Bento-grid home with editable display name, real workspace counts, resume last opened project, projects requiring Git attention, real 14-day local commit histogram (omitted when zero), recent Git activity, and pending tasks preview.
- **Project Discovery & Management**: Automatically discovers Git repositories among immediate child folders of `C:\Projects` (configurable), detects languages and frameworks, supports pinning, favorites, search, filtering, sorting, card/compact list views, and safe removal (never deletes files on disk).
- **Git Activity (Read-Only)**: Displays branch, upstream ahead/behind counts (explicitly based on locally known upstream refs), working tree status, uncommitted/untracked files, redacted remote URLs, and a chronological commit timeline.
- **Quick Actions**: Open project in File Explorer, open PowerShell in a validated directory, copy path, copy redacted repository URL, open details, or generate AI context.
- **Command Vault (Copy-Only)**: Searchable, filterable command library with categories, project links, favorites, and clearly labeled example commands for Git, Python, Flutter, and Rust.
- **Notes and Tasks**: Persistent Markdown-compatible project notes, next-step field, and unified task checklists with priority levels and filters.
- **AI Context Generator**: Live structured Markdown builder with section toggles, character count, approximate token count, size limit, clipboard copy, `.md` export, and strict sensitive-file exclusions.
- **Command Palette (`Ctrl+K`)**: Raycast-inspired global launcher for projects, navigation, saved commands, and quick actions.
- **Themes & Accents**: Dark (default), OLED black, Warm light, and System themes, plus 7 accent presets and a custom hex color picker with accessible foreground contrast.

## Architecture

```text
DevDesk/
├── run.bat                  # Single-click Windows launcher
├── backend/                 # Python stdlib HTTP server, SQLite, Git, discovery, context gen
├── frontend/                # HTML5 shell, CSS design tokens, vanilla JS ES modules
├── assets/                  # Original DevDesk SVG logo and favicon
├── data/                    # Runtime SQLite database (gitignored)
└── tests/                   # Automated unittest suite
```

## Installation & Launch

1. Ensure Python 3.11+ and Git CLI are available on `PATH`.
2. Double-click `run.bat` (or run `run.bat` from PowerShell/CMD).
3. DevDesk binds exclusively to `127.0.0.1` (default port `4173`, with automatic fallback if busy) and opens in your default browser.

To run without automatically opening a browser:

```powershell
python -m backend --no-browser
```

To run the automated test suite:

```powershell
python -m unittest discover -s tests -v
```

## Security Considerations

- Binds strictly to `127.0.0.1`; never listens on public interfaces.
- No permissive CORS headers; `Host` and `Origin` headers are validated.
- State-changing endpoints (`POST`, `PATCH`, `PUT`, `DELETE`) require a per-session `X-DevDesk-CSRF` token.
- All SQLite queries are parameterized.
- All Git CLI calls use argument arrays with `shell=False` and timeouts, and are strictly read-only.
- Embedded credentials and token query parameters are redacted from remote URLs.
- Command Vault is copy-only; arbitrary command execution is never exposed.
- AI Context excludes `.env*`, credentials, private keys, tokens, `.git`, `node_modules`, `.venv`, `build`, `dist`, and binary files, and never includes arbitrary source file contents.
- All rendered user content is HTML-escaped.

## Known Limitations

- Discovery scans immediate child directories only (by design, to stay fast and avoid scanning entire drives).
- Ahead/behind counts reflect locally known upstream refs only; run `git fetch` yourself when you want updated remote refs.
- Quick actions for File Explorer and PowerShell are Windows-specific.

## License

MIT License — see [LICENSE](LICENSE).
