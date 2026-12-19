# DevDesk Architecture (v2.0.0)

## Layers
- **Backend (`backend/`)**: Zero-dependency Python 3.12 standard library.
  - `server.py`: `ThreadingHTTPServer` bound strictly to `127.0.0.1` with security headers, Host/Origin/CSRF enforcement, and REST API routing.
  - `migrations.py`: Versioned transactional SQLite migrations (`schema_migrations`).
  - `db.py`: Thread-safe parameterized SQLite CRUD layer.
  - `jobs.py`: Bounded `ThreadPoolExecutor` job manager with deduplication, progress, and cancellation.
  - `git_service.py`: Strictly read-only Git CLI wrapper with TTL cache.
  - `discovery.py`: Immediate-child Git discovery and stack detection.
  - `handoff.py`: Deterministic AI Agent Handoff prompt builder with priority-aware context budgets.
  - `intelligence.py`: Transparent project metadata inspector and Portfolio Studio templates.
  - `storage.py`: Read-only artifact scanner skipping symlinks, junctions, and reparse points.
  - `sysmon.py`: Lightweight Windows system monitor using `ctypes` and optional `nvidia-smi`.
  - `backup.py`: Consistent SQLite backups, retention pruning, JSON export/import validation.
- **Frontend (`frontend/`)**: Vanilla HTML5, CSS3 design tokens, and ES modules with hash routing (`#/...`).
- **Database (`data/devdesk.db`)**: Local SQLite database (WAL mode, foreign keys on). Backups stored in `data/backups/`.
