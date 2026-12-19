# Security Policy

DevDesk is a local-first application bound exclusively to `127.0.0.1`. See [docs/SECURITY.md](docs/SECURITY.md) for the complete security architecture, threat boundaries, and known limitations.

Key guarantees:
- No external network requests, telemetry, or cloud sync.
- Strict `Host`, `Origin`, and per-session `X-DevDesk-CSRF` checks on mutating API routes.
- Strictly read-only Git subprocess calls (`shell=False`, timeouts).
- Copy-only Command Vault and Snippet Vault (never executes stored content).
- Safe Workspace Launcher with fixed allowlist (`explorer.exe`, `powershell.exe -NoProfile`, detected code editors).
- Sensitive-file exclusions and conservative credential heuristics on AI Context / Handoff generation.
