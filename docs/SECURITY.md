# DevDesk Security Model

- **Network exposure**: Binds exclusively to `127.0.0.1`. No telemetry, no external network calls.
- **CSRF & Origin**: Validates `Host` and `Origin` headers; all mutating requests (`POST`, `PATCH`, `PUT`, `DELETE`) require the per-session `X-DevDesk-CSRF` token. No permissive CORS headers.
- **Headers**: Strict CSP (`default-src 'self'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`.
- **Subprocess safety**: All Git CLI and optional `nvidia-smi` calls use argument arrays with `shell=False` and bounded timeouts. Git operations are strictly read-only.
- **Command Vault**: Copy-only; arbitrary command execution is never exposed over HTTP.
- **Filesystem safety**: Path validation and `is_path_within()` guards on static assets, backups, and `/api/storage/open`. Storage scanner skips symlinks, junctions, and reparse points.
- **Sensitive data exclusions**: AI Context & Handoff prompts automatically exclude `.env*`, credentials, private keys, tokens, `.git`, `node_modules`, `.venv`, `build`, `dist`, and binaries, and never include arbitrary source file contents.
- **SQL & XSS safety**: Parameterized SQLite queries everywhere; all user-controlled values are HTML-escaped prior to DOM insertion (including `renderSafeMarkdown`).
