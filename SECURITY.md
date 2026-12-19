# Security Policy

## Local-First Security Architecture

DevDesk is designed strictly for single-user local execution:

- **Loopback only**: Binds exclusively to `127.0.0.1`.
- **CSRF & origin protection**: Enforces `Host`, `Origin`, and `X-DevDesk-CSRF` checks on API requests with no permissive CORS headers.
- **Read-only Git**: Fixed argument arrays (`shell=False`), timeouts, `core.fsmonitor=false`, `core.pager=cat`, `gc.auto=0`, `--no-ext-diff`, `--no-textconv`, `diff.external=`, and `core.quotepath=false`.
- **Path containment**: Code Explorer blocks traversal, UNC/device paths, Alternate Data Streams, symlinks, Windows junctions/reparse points, binary/oversized files, and sensitive files (`.env*`, keys, credentials).
- **Copy-only vaults**: Command Vault and Snippet Vault never execute stored content.

## Reporting a Vulnerability

If you discover a security vulnerability, please do **not** open a public issue containing exploit details or private data.

Include:
1. Affected DevDesk version and OS.
2. Minimal reproduction steps using disposable test data.
3. Expected vs actual behavior and impact.

Please never attach production databases (`data/devdesk.db`), backups, credentials, or `.env` files to reports.
