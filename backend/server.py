"""Local-only HTTP server and REST API for DevDesk v2.0."""

from __future__ import annotations

import json
import mimetypes
import re
import time
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from .actions import open_in_explorer, open_in_powershell
from .activity import aggregate_activity
from .ai_center import AICenterRepository
from .code_explorer import get_git_diff, list_directory, read_source_file, search_project_text
from .diagnostics import run_diagnostics, verify_backup_file
from .project_intel import build_project_intelligence
from .studio import DOC_TYPES as STUDIO_DOC_TYPES, StudioRepository, generate_studio_document
from .backup import (
    build_json_export_payload,
    create_sqlite_backup,
    delete_backup_file,
    list_backups,
    validate_import_payload,
)
from .config import (
    APP_NAME,
    APP_VERSION,
    ASSETS_DIR,
    DEFAULT_BACKUP_DIR,
    DEFAULT_DASHBOARD_WIDGET_ORDER,
    DEFAULT_DASHBOARD_WIDGETS,
    DEFAULT_DB_PATH,
    FRONTEND_DIR,
    SCHEMA_VERSION,
    VALID_ACCENTS,
    VALID_THEMES,
)
from .context_gen import generate_ai_context
from .db import Database, utc_now_iso
from .db_v3 import V3Repository
from .deps_inspector import inspect_project_dependencies
from .discovery import detect_stack, discover_git_repositories
from .env_inspector import inspect_environment
from .git_service import GitStatusCache
from .handoff import AGENT_PROFILES, HANDOFF_TYPES, generate_handoff_prompt
from .intelligence import build_portfolio_templates, inspect_project_intelligence
from .jobs import JobManager
from .launcher import detect_editors, launch_workspace_components
from .security import (
    SecurityError,
    detect_likely_secrets,
    generate_csrf_token,
    is_allowed_host,
    is_allowed_origin,
    is_path_within,
    validate_directory_path,
    validate_hex_color,
    verify_csrf_token,
)
from .storage import scan_projects_storage
from .sysmon import get_system_snapshot

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("application/javascript", ".mjs")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("text/css", ".css")

CSP_HEADER = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "font-src 'self' data:; "
    "connect-src 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)


def _commit_local_date(iso_str: str | None) -> str:
    """Convert an ISO commit timestamp to the machine's local calendar date (YYYY-MM-DD)."""
    if not iso_str:
        return ""
    try:
        dt = datetime.fromisoformat(iso_str)
        if dt.tzinfo is not None:
            return dt.astimezone().date().isoformat()
        return dt.date().isoformat()
    except ValueError:
        return iso_str[:10]


class DevDeskServer(ThreadingHTTPServer):
    """Custom ThreadingHTTPServer holding shared DevDesk v2.0 state."""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self,
        server_address: tuple[str, int],
        *,
        db_path: Path | str = DEFAULT_DB_PATH,
        backup_dir: Path | str = DEFAULT_BACKUP_DIR,
        instance_nonce: str | None = None,
    ) -> None:
        from .instance import generate_instance_nonce, hash_data_dir

        self.db_path = Path(db_path)
        self.backup_dir = Path(backup_dir)
        self.db = Database(self.db_path)
        self.v3 = V3Repository(self.db)
        self.ai_center = AICenterRepository(self.db, self.v3)
        self.studio = StudioRepository(self.db)
        self.git_cache = GitStatusCache()
        self.jobs = JobManager(max_workers=3)
        self.csrf_token = generate_csrf_token()
        self.instance_nonce = instance_nonce or generate_instance_nonce()
        self.data_dir_hash = hash_data_dir(self.db_path.parent)
        self.started_at = time.time()
        super().__init__(server_address, DevDeskHandler)
        self.backfill_missing_stacks()

    def backfill_missing_stacks(self) -> int:
        """Fill empty stored languages/frameworks using detect_stack() without overwriting manual values."""
        updated = 0
        for p in self.db.list_projects():
            if p.get("languages"):
                continue
            p_path = Path(str(p.get("path") or ""))
            if not p_path.exists() or not p_path.is_dir():
                continue
            try:
                langs, fws = detect_stack(p_path)
            except OSError:
                continue
            if langs or fws:
                self.db.create_or_update_discovered_project(
                    name=str(p["name"]),
                    path=str(p["path"]),
                    languages=langs,
                    frameworks=fws or list(p.get("frameworks") or []),
                )
                updated += 1
        return updated

    def ensure_initial_discovery(self) -> int:
        if self.db.list_projects():
            return 0
        discovery_dir = self.db.get_settings().get("discovery_dir", "")
        if not discovery_dir:
            return 0
        try:
            repos = discover_git_repositories(discovery_dir)
        except SecurityError:
            return 0
        added = 0
        for repo in repos:
            _, created = self.db.create_or_update_discovered_project(
                name=str(repo["name"]),
                path=str(repo["path"]),
                languages=list(repo["languages"]),  # type: ignore[arg-type]
                frameworks=list(repo["frameworks"]),  # type: ignore[arg-type]
            )
            if created:
                added += 1
        return added


class DevDeskHandler(BaseHTTPRequestHandler):
    server: DevDeskServer  # type: ignore[assignment]
    protocol_version = "HTTP/1.1"
    timeout = 15

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        pass

    # ── Helpers ──────────────────────────────────────────────────────────────

    def _set_security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", CSP_HEADER)
        self.send_header("Cache-Control", "no-store")

    def _send_json(self, status: int, payload: Any) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._set_security_headers()
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, status: int, message: str) -> None:
        # Drain small unread request body on Windows loopback so 403/400 responses
        # are never aborted with WinError 10053 (TCP RST). Only drain if
        # _read_json_body() has not already consumed the body.
        if not getattr(self, "_body_read", False):
            try:
                length = int(self.headers.get("Content-Length", "0") or 0)
                if 0 < length <= 65536 and self.rfile is not None:
                    self.rfile.read(length)
                    self._body_read = True
            except Exception:
                pass
        self._send_json(status, {"error": message})

    def _read_json_body(self) -> dict[str, Any]:
        length_str = self.headers.get("Content-Length", "0")
        try:
            length = int(length_str)
        except ValueError as exc:
            raise ValueError("Invalid Content-Length header.") from exc
        if length < 0 or length > 6 * 1024 * 1024:
            raise ValueError("Request body size out of allowed range.")
        if length == 0:
            self._body_read = True
            return {}
        raw = self.rfile.read(length)
        self._body_read = True
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("JSON payload must be an object.")
        return data

    def _check_host_and_origin(self) -> bool:
        port = self.server.server_port
        if not is_allowed_host(self.headers.get("Host"), port):
            self._send_error_json(HTTPStatus.FORBIDDEN, "Invalid Host header.")
            return False
        if not is_allowed_origin(self.headers.get("Origin"), port):
            self._send_error_json(HTTPStatus.FORBIDDEN, "Cross-origin request denied.")
            return False
        return True

    def _check_csrf(self) -> bool:
        if not verify_csrf_token(self.server.csrf_token, self.headers.get("X-DevDesk-CSRF")):
            self._send_error_json(HTTPStatus.FORBIDDEN, "Missing or invalid CSRF token.")
            return False
        return True

    def _enrich_projects(self, projects: list[dict[str, Any]], *, force_refresh: bool = False) -> list[dict[str, Any]]:
        git_map = self.server.git_cache.get_many([p["path"] for p in projects], force_refresh=force_refresh)
        enriched = []
        for p in projects:
            item = dict(p)
            st = git_map.get(p["path"])
            item["git"] = st
            item["exists"] = bool(st and st.get("exists", False))
            enriched.append(item)
        return enriched

    # ── HTTP Dispatch ────────────────────────────────────────────────────────

    def _safe_dispatch(self, fn, *args) -> None:
        try:
            fn(*args)
        except (ValueError, TypeError) as exc:
            self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc) or "Invalid request parameter.")
        except SecurityError as exc:
            self._send_error_json(HTTPStatus.FORBIDDEN, str(exc))
        except Exception:
            self._send_error_json(HTTPStatus.INTERNAL_SERVER_ERROR, "Internal server error.")

    def do_GET(self) -> None:  # noqa: N802
        self._body_read = False
        if not self._check_host_and_origin():
            return
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/"):
            self._safe_dispatch(self._handle_api_get, parsed.path, parse_qs(parsed.query))
            return
        self._serve_static(parsed.path)

    def do_POST(self) -> None:  # noqa: N802
        self._body_read = False
        if not self._check_host_and_origin() or not self._check_csrf():
            return
        self._safe_dispatch(self._handle_api_post, urlparse(self.path).path)

    def do_PATCH(self) -> None:  # noqa: N802
        self._body_read = False
        if not self._check_host_and_origin() or not self._check_csrf():
            return
        self._safe_dispatch(self._handle_api_patch, urlparse(self.path).path)

    def do_PUT(self) -> None:  # noqa: N802
        self._body_read = False
        if not self._check_host_and_origin() or not self._check_csrf():
            return
        self._safe_dispatch(self._handle_api_patch, urlparse(self.path).path)

    def do_DELETE(self) -> None:  # noqa: N802
        self._body_read = False
        if not self._check_host_and_origin() or not self._check_csrf():
            return
        self._safe_dispatch(self._handle_api_delete, urlparse(self.path).path)

    # ── Static Files ─────────────────────────────────────────────────────────

    def _serve_static(self, raw_path: str) -> None:
        clean_path = unquote(raw_path)
        if clean_path in ("/", "/index.html"):
            index_file = FRONTEND_DIR / "index.html"
            if not index_file.exists():
                self._send_error_json(HTTPStatus.NOT_FOUND, "Frontend index not found.")
                return
            html = index_file.read_text(encoding="utf-8").replace("__DEVDESK_CSRF__", self.server.csrf_token)
            body = html.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self._set_security_headers()
            self.end_headers()
            self.wfile.write(body)
            return

        if clean_path.startswith("/assets/"):
            target = (ASSETS_DIR / clean_path[len("/assets/"):]).resolve(strict=False)
            root = ASSETS_DIR.resolve(strict=False)
        else:
            target = (FRONTEND_DIR / clean_path.lstrip("/")).resolve(strict=False)
            root = FRONTEND_DIR.resolve(strict=False)

        if not is_path_within(target, root) or not target.exists() or not target.is_file():
            if "." not in Path(clean_path).name:
                self._serve_static("/index.html")
                return
            self._send_error_json(HTTPStatus.NOT_FOUND, "File not found.")
            return

        mime, _ = mimetypes.guess_type(str(target))
        content = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(content)))
        self._set_security_headers()
        self.end_headers()
        self.wfile.write(content)

    # ── API GET ──────────────────────────────────────────────────────────────

    def _handle_api_get(self, path: str, query: dict[str, list[str]]) -> None:
        db = self.server.db

        if path == "/api/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "status": "ok",
                    "app": APP_NAME,
                    "version": APP_VERSION,
                    "schema_version": db.schema_version(),
                    "uptime_sec": round(time.time() - self.server.started_at, 1),
                    "instance_nonce": self.server.instance_nonce,
                    "data_dir_hash": self.server.data_dir_hash,
                },
            )
            return

        if path == "/api/bootstrap":
            force = query.get("refresh", ["0"])[0] == "1"
            self._send_json(
                HTTPStatus.OK,
                {
                    "app": {"name": APP_NAME, "version": APP_VERSION, "schema_version": db.schema_version()},
                    "settings": db.get_settings(),
                    "projects": self._enrich_projects(db.list_projects(), force_refresh=force),
                    "tasks": db.list_tasks(),
                    "commands": db.list_commands(),
                    "milestones": db.list_milestones(),
                    "notes": db.list_notes(),
                    "active_session": db.get_active_session(),
                    "notifications": db.list_notifications(),
                    "agent_profiles": list(AGENT_PROFILES.values()),
                    "handoff_types": [{"id": k, **v} for k, v in HANDOFF_TYPES.items()],
                },
            )
            return

        if path == "/api/dashboard":
            force = query.get("refresh", ["0"])[0] == "1"
            range_raw = query.get("days", ["14"])[0]
            days = int(range_raw) if range_raw.isdigit() else 14
            days = max(7, min(days, 90))
            settings = db.get_settings()
            projects = self._enrich_projects(db.list_projects(include_archived=False), force_refresh=force)
            tasks = db.list_tasks()
            commands = db.list_commands()
            milestones = db.list_milestones()
            focus = db.get_focus_totals()
            storage_items = db.list_storage_scans()

            attention = [p for p in projects if p.get("git", {}).get("needs_attention")]
            pinned = [p for p in projects if p.get("is_pinned")]
            recent_projects = sorted(
                [p for p in projects if p.get("last_opened_at")],
                key=lambda x: x.get("last_opened_at") or "",
                reverse=True,
            )[:5] or projects[:5]

            activity = []
            # Use local calendar date so commits made after midnight local time
            # (e.g. 02:15 IST Dec 20) appear on Dec 20 instead of UTC Dec 19.
            today = datetime.now().astimezone().date()
            day_buckets = {(today - timedelta(days=i)).isoformat(): 0 for i in range(days - 1, -1, -1)}
            for p in projects:
                git = p.get("git") or {}
                for c in (git.get("recent_commits") or [])[:25]:
                    activity.append({"project_id": p["id"], "project_name": p["name"], "branch": git.get("branch", ""), **c})
                    d = _commit_local_date(c.get("date"))
                    if d in day_buckets:
                        day_buckets[d] += 1
            activity.sort(key=lambda x: x.get("date", ""), reverse=True)
            commit_series = [{"date": k, "count": v} for k, v in day_buckets.items()]

            pending_tasks = [t for t in tasks if t["status"] == "pending"]
            upcoming_milestones = [m for m in milestones if m.get("status") != "completed"][:4]
            last_opened = recent_projects[0] if recent_projects and recent_projects[0].get("last_opened_at") else None
            total_artifact_bytes = sum(int(i.get("size_bytes") or 0) for i in storage_items)
            sys_snap = get_system_snapshot("C:\\", include_gpu=False)

            self._send_json(
                HTTPStatus.OK,
                {
                    "display_name": settings.get("display_name", "Suyash"),
                    "widgets": settings.get("dashboard_widgets", DEFAULT_DASHBOARD_WIDGETS),
                    "widget_order": settings.get("dashboard_widget_order", DEFAULT_DASHBOARD_WIDGET_ORDER),
                    "local_date": today.isoformat(),
                    "counts": {
                        "projects": len(projects),
                        "attention": len(attention),
                        "pending_tasks": len(pending_tasks),
                        "commands": len(commands),
                    },
                    "last_opened": last_opened,
                    "pinned_projects": pinned[:4],
                    "recent_projects": recent_projects,
                    "attention_projects": attention[:6],
                    "recent_activity": activity[:10],
                    "commit_series": commit_series,
                    "commit_days": days,
                    "pending_tasks_preview": pending_tasks[:6],
                    "upcoming_milestones": upcoming_milestones,
                    "recent_handoffs": db.list_handoff_history(limit=4),
                    "focus": focus,
                    "active_session": db.get_active_session(),
                    "storage_summary": {
                        "total_bytes": total_artifact_bytes,
                        "artifact_count": len(storage_items),
                        "last_scanned_at": storage_items[0]["scanned_at"] if storage_items else None,
                    },
                    "system_summary": {
                        "memory": sys_snap.get("memory"),
                        "disk": sys_snap.get("disk"),
                        "uptime_sec": sys_snap.get("uptime_sec"),
                        "devdesk_memory_bytes": sys_snap.get("devdesk_memory_bytes"),
                    },
                    "quotas_summary": [
                        {"id": q["id"], "service_name": q["service_name"], "usage_percent": q["usage_percent"], "is_low": q["is_low"], "reset_at": q["reset_at"]}
                        for q in self.server.v3.list_quotas()[:4]
                    ],
                    "agent_tasks_summary": self.server.v3.list_agent_tasks()[:4],
                    "journal_summary": self.server.v3.weekly_journal_summary(),
                    "recent_knowledge": self.server.v3.list_knowledge()[:4],
                    "workspaces_summary": self.server.v3.list_workspaces()[:4],
                },
            )
            return

        if path == "/api/projects":
            force = query.get("refresh", ["0"])[0] == "1"
            self._send_json(HTTPStatus.OK, {"projects": self._enrich_projects(db.list_projects(), force_refresh=force)})
            return

        m = re.fullmatch(r"/api/projects/(\d+)", path)
        if m:
            pid = int(m.group(1))
            project = db.get_project(pid)
            if not project:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Project not found.")
                return
            force = query.get("refresh", ["0"])[0] == "1"
            git_status = self.server.git_cache.get(project["path"], force_refresh=force, commit_limit=30)
            project["git"] = git_status
            project["exists"] = bool(git_status.get("exists", False))
            self._send_json(
                HTTPStatus.OK,
                {
                    "project": project,
                    "tasks": db.list_tasks(project_id=pid),
                    "commands": db.list_commands(project_id=pid),
                    "milestones": db.list_milestones(project_id=pid),
                    "notes": db.list_notes(project_id=pid),
                    "sessions": db.list_sessions(project_id=pid, limit=25),
                    "handoffs": db.list_handoff_history(project_id=pid, limit=15),
                    "intelligence": inspect_project_intelligence(project, git_status),
                },
            )
            return

        m_intel = re.fullmatch(r"/api/projects/(\d+)/portfolio", path)
        if m_intel:
            pid = int(m_intel.group(1))
            project = db.get_project(pid)
            if not project:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Project not found.")
                return
            git_status = self.server.git_cache.get(project["path"])
            intel = inspect_project_intelligence(project, git_status)
            profile = db.get_portfolio_profile(pid)
            templates = build_portfolio_templates(project, profile, intel)
            self._send_json(
                HTTPStatus.OK,
                {"project": project, "profile": profile, "intelligence": intel, "templates": templates},
            )
            return

        if path == "/api/git-activity":
            force = query.get("refresh", ["0"])[0] == "1"
            days_raw = query.get("days", ["90"])[0]
            days = int(days_raw) if days_raw.isdigit() else 90
            days = max(7, min(days, 365))
            projects = self._enrich_projects(db.list_projects(), force_refresh=force)
            today = datetime.now().astimezone().date()
            heatmap = {(today - timedelta(days=i)).isoformat(): 0 for i in range(min(days, 90) - 1, -1, -1)}
            activity = []
            repos = []
            for p in projects:
                git = p.get("git") or {}
                repos.append(
                    {
                        "id": p["id"],
                        "name": p["name"],
                        "path": p["path"],
                        "exists": p.get("exists", False),
                        "languages": p.get("languages", []),
                        "is_favorite": p.get("is_favorite", False),
                        "git": git,
                    }
                )
                for c in (git.get("recent_commits") or [])[:25]:
                    activity.append({"project_id": p["id"], "project_name": p["name"], "branch": git.get("branch", ""), **c})
                    d = _commit_local_date(c.get("date"))
                    if d in heatmap:
                        heatmap[d] += 1
            activity.sort(key=lambda x: x.get("date", ""), reverse=True)
            self._send_json(
                HTTPStatus.OK,
                {
                    "note": "All ahead/behind counts are based on locally known upstream references. Local commit history does not necessarily represent all remote GitHub activity. DevDesk never auto-fetches or modifies repositories.",
                    "repositories": repos,
                    "timeline": activity[:80],
                    "heatmap": [{"date": k, "count": v} for k, v in heatmap.items()],
                },
            )
            return

        if path == "/api/commands":
            pid_raw = query.get("project_id", [None])[0]
            pid = int(pid_raw) if pid_raw and pid_raw.isdigit() else None
            self._send_json(
                HTTPStatus.OK,
                {
                    "commands": db.list_commands(
                        project_id=pid,
                        category=query.get("category", [None])[0],
                        favorite=True if query.get("favorite", [None])[0] == "1" else None,
                        query=query.get("q", [None])[0],
                    )
                },
            )
            return

        if path == "/api/tasks":
            pid_raw = query.get("project_id", [None])[0]
            pid = int(pid_raw) if pid_raw and pid_raw.isdigit() else None
            self._send_json(
                HTTPStatus.OK,
                {
                    "tasks": db.list_tasks(
                        project_id=pid,
                        status=query.get("status", [None])[0],
                        priority=query.get("priority", [None])[0],
                    )
                },
            )
            return

        if path == "/api/milestones":
            pid_raw = query.get("project_id", [None])[0]
            pid = int(pid_raw) if pid_raw and pid_raw.isdigit() else None
            self._send_json(HTTPStatus.OK, {"milestones": db.list_milestones(project_id=pid)})
            return

        if path == "/api/notes":
            pid_raw = query.get("project_id", [None])[0]
            pid = int(pid_raw) if pid_raw and pid_raw.isdigit() else None
            self._send_json(HTTPStatus.OK, {"notes": db.list_notes(project_id=pid, query=query.get("q", [None])[0])})
            return

        if path == "/api/sessions":
            self._send_json(
                HTTPStatus.OK,
                {
                    "active": db.get_active_session(),
                    "sessions": db.list_sessions(limit=50),
                    "totals": db.get_focus_totals(),
                },
            )
            return

        if path == "/api/handoffs":
            self._send_json(
                HTTPStatus.OK,
                {
                    "agent_profiles": list(AGENT_PROFILES.values()),
                    "handoff_types": [{"id": k, **v} for k, v in HANDOFF_TYPES.items()],
                    "templates": db.list_handoff_templates(),
                    "history": db.list_handoff_history(limit=40),
                },
            )
            return

        if path == "/api/search":
            q = query.get("q", [""])[0]
            self._send_json(HTTPStatus.OK, {"results": db.universal_search(q)})
            return

        if path == "/api/storage":
            items = db.list_storage_scans()
            total_bytes = sum(int(i.get("size_bytes") or 0) for i in items)
            by_cat: dict[str, int] = {}
            by_proj: dict[str, int] = {}
            for i in items:
                by_cat[i["category"]] = by_cat.get(i["category"], 0) + int(i["size_bytes"] or 0)
                by_proj[i["project_name"] or "Unknown"] = by_proj.get(i["project_name"] or "Unknown", 0) + int(i["size_bytes"] or 0)
            self._send_json(
                HTTPStatus.OK,
                {
                    "items": items,
                    "total_bytes": total_bytes,
                    "by_category": [{"category": k, "bytes": v} for k, v in sorted(by_cat.items(), key=lambda kv: kv[1], reverse=True)],
                    "by_project": [{"project": k, "bytes": v} for k, v in sorted(by_proj.items(), key=lambda kv: kv[1], reverse=True)],
                    "last_scanned_at": items[0]["scanned_at"] if items else None,
                    "note": "Detected artifact directories may be required by active projects. DevDesk never deletes files automatically.",
                },
            )
            return

        if path == "/api/system":
            self._send_json(HTTPStatus.OK, get_system_snapshot("C:\\"))
            return

        if path == "/api/analytics":
            projects = self._enrich_projects(db.list_projects())
            tasks = db.list_tasks()
            milestones = db.list_milestones()
            focus = db.get_focus_totals()
            v3 = self.server.v3
            workflows = self.server.ai_center.list_workflows()
            agent_tasks = v3.list_agent_tasks()
            knowledge = v3.list_knowledge()
            snippets = v3.list_snippets()
            drafts = self.server.studio.list_drafts()
            journal = v3.list_journal(limit=100)

            by_status: dict[str, int] = {}
            by_lang: dict[str, int] = {}
            today = datetime.now().astimezone().date()
            range_raw = query.get("days", ["30"])[0]
            trend_days = max(7, min(int(range_raw) if range_raw.isdigit() else 30, 90))
            commit_trend = {(today - timedelta(days=i)).isoformat(): 0 for i in range(trend_days - 1, -1, -1)}

            for p in projects:
                st = p.get("status") or "active"
                by_status[st] = by_status.get(st, 0) + 1
                for l in p.get("languages") or []:
                    by_lang[l] = by_lang.get(l, 0) + 1
                for c in (p.get("git", {}).get("recent_commits") or []):
                    d = _commit_local_date(c.get("date"))
                    if d in commit_trend:
                        commit_trend[d] += 1

            completed_by_day: dict[str, int] = {(today - timedelta(days=i)).isoformat(): 0 for i in range(13, -1, -1)}
            for t in tasks:
                if t.get("completed_at"):
                    d = _commit_local_date(t["completed_at"])
                    if d in completed_by_day:
                        completed_by_day[d] += 1

            wf_by_agent: dict[str, int] = {}
            for w in workflows:
                wf_by_agent[w["agent_id"]] = wf_by_agent.get(w["agent_id"], 0) + 1
            at_by_status: dict[str, int] = {}
            for at in agent_tasks:
                at_by_status[at["status"]] = at_by_status.get(at["status"], 0) + 1
            kb_by_cat: dict[str, int] = {}
            for k in knowledge:
                kb_by_cat[k["category"]] = kb_by_cat.get(k["category"], 0) + 1
            sn_by_lang: dict[str, int] = {}
            for sn in snippets:
                sn_by_lang[sn["language"]] = sn_by_lang.get(sn["language"], 0) + 1
            drafts_by_type: dict[str, int] = {}
            for dr in drafts:
                drafts_by_type[dr["doc_type"]] = drafts_by_type.get(dr["doc_type"], 0) + 1

            self._send_json(
                HTTPStatus.OK,
                {
                    "projects_total": len(projects),
                    "attention_count": sum(1 for p in projects if p.get("git", {}).get("needs_attention")),
                    "by_status": [{"label": k, "count": v} for k, v in sorted(by_status.items(), key=lambda kv: kv[1], reverse=True)],
                    "by_language": [{"label": k, "count": v} for k, v in sorted(by_lang.items(), key=lambda kv: kv[1], reverse=True)],
                    "commit_trend": [{"date": k, "count": v} for k, v in commit_trend.items()],
                    "task_trend": [{"date": k, "count": v} for k, v in completed_by_day.items()],
                    "tasks_summary": {
                        "total": len(tasks),
                        "pending": sum(1 for t in tasks if t["status"] == "pending"),
                        "completed": sum(1 for t in tasks if t["status"] == "completed"),
                        "overdue": sum(1 for t in tasks if t.get("is_overdue")),
                    },
                    "focus": focus,
                    "milestones": milestones[:12],
                    "ai_summary": {
                        "workflows_total": len(workflows),
                        "workflows_completed": sum(1 for w in workflows if w["status"] == "completed"),
                        "workflows_by_agent": [{"label": k, "count": v} for k, v in sorted(wf_by_agent.items(), key=lambda kv: kv[1], reverse=True)],
                        "agent_tasks_by_status": [{"label": k, "count": v} for k, v in sorted(at_by_status.items(), key=lambda kv: kv[1], reverse=True)],
                    },
                    "knowledge_summary": {
                        "entries_total": len(knowledge),
                        "snippets_total": len(snippets),
                        "journal_total": len(journal),
                        "drafts_total": len(drafts),
                        "kb_by_category": [{"label": k, "count": v} for k, v in sorted(kb_by_cat.items(), key=lambda kv: kv[1], reverse=True)],
                        "snippets_by_language": [{"label": k, "count": v} for k, v in sorted(sn_by_lang.items(), key=lambda kv: kv[1], reverse=True)],
                        "drafts_by_type": [{"label": k, "count": v} for k, v in sorted(drafts_by_type.items(), key=lambda kv: kv[1], reverse=True)],
                    },
                    "disclaimer": "Metrics reflect actual local workspace records and local Git history only, not developer quality.",
                },
            )
            return

        if path == "/api/jobs":
            self._send_json(HTTPStatus.OK, {"jobs": self.server.jobs.list()})
            return

        m_job = re.fullmatch(r"/api/jobs/([a-zA-Z0-9]+)", path)
        if m_job:
            job = self.server.jobs.get(m_job.group(1))
            if not job:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Job not found.")
                return
            self._send_json(HTTPStatus.OK, {"job": job})
            return

        if path == "/api/notifications":
            self._send_json(HTTPStatus.OK, {"notifications": db.list_notifications()})
            return

        if path == "/api/backups":
            self._send_json(
                HTTPStatus.OK,
                {
                    "backups": list_backups(self.server.backup_dir),
                    "db_path": str(self.server.db_path),
                    "backup_dir": str(self.server.backup_dir),
                },
            )
            return

        # ── DevDesk v3.0 GET Endpoints ───────────────────────────────────────
        v3 = self.server.v3
        if path == "/api/agents":
            self._send_json(HTTPStatus.OK, {"profiles": v3.list_agent_profiles(), "tasks": v3.list_agent_tasks()})
            return
        if path == "/api/quotas":
            self._send_json(HTTPStatus.OK, {"quotas": self.server.ai_center.enrich_quotas(v3.list_quotas())})
            return
        if path == "/api/ai-workflows":
            pid_raw = query.get("project_id", [None])[0]
            pid = int(pid_raw) if pid_raw and pid_raw.isdigit() else None
            self._send_json(
                HTTPStatus.OK,
                {
                    "workflows": self.server.ai_center.list_workflows(status=query.get("status", [None])[0], project_id=pid),
                    "profiles": v3.list_agent_profiles(),
                    "handoff_types": [{"id": k, **v} for k, v in HANDOFF_TYPES.items()],
                },
            )
            return
        if path == "/api/ai-plans":
            self._send_json(
                HTTPStatus.OK,
                {
                    "plans": self.server.ai_center.list_plans(),
                    "profiles": v3.list_agent_profiles(),
                },
            )
            return
        if path == "/api/knowledge":
            self._send_json(HTTPStatus.OK, {"entries": v3.list_knowledge(query=query.get("q", [None])[0], category=query.get("category", [None])[0])})
            return
        if path == "/api/snippets":
            self._send_json(HTTPStatus.OK, {"snippets": v3.list_snippets(query=query.get("q", [None])[0], language=query.get("language", [None])[0])})
            return
        if path == "/api/journal":
            self._send_json(HTTPStatus.OK, {"entries": v3.list_journal(query=query.get("q", [None])[0]), "weekly": v3.weekly_journal_summary()})
            return
        if path == "/api/workspaces":
            self._send_json(HTTPStatus.OK, {"workspaces": v3.list_workspaces(), "editors": detect_editors()})
            return
        if path == "/api/environment":
            force = query.get("refresh", ["0"])[0] == "1"
            self._send_json(HTTPStatus.OK, inspect_environment(force=force))
            return
        if path == "/api/dependencies":
            pid_raw = query.get("project_id", [None])[0]
            projects = [db.get_project(int(pid_raw))] if pid_raw and pid_raw.isdigit() else db.list_projects()
            projects = [p for p in projects if p]
            self._send_json(HTTPStatus.OK, {"projects": [inspect_project_dependencies(p) for p in projects]})
            return

        # ── DevDesk v3.4 Intelligence & Read-Only Code Explorer ──────────────
        if path == "/api/intelligence":
            pid_raw = query.get("project_id", [None])[0]
            force = query.get("refresh", ["0"])[0] == "1"
            if not pid_raw or not pid_raw.isdigit():
                self._send_error_json(HTTPStatus.BAD_REQUEST, "Valid project_id is required.")
                return
            project = db.get_project(int(pid_raw))
            if not project:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Project not found.")
                return
            git_st = self.server.git_cache.get(project["path"], force_refresh=force)
            report = build_project_intelligence(project, git_st, db.list_tasks(project_id=project["id"]), db.list_milestones(project_id=project["id"]), force=force)
            self._send_json(HTTPStatus.OK, report)
            return

        if path == "/api/explorer/tree":
            pid_raw = query.get("project_id", [None])[0]
            rel = query.get("path", [""])[0]
            if not pid_raw or not pid_raw.isdigit():
                self._send_error_json(HTTPStatus.BAD_REQUEST, "Valid project_id is required.")
                return
            project = db.get_project(int(pid_raw))
            if not project:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Project not found.")
                return
            try:
                self._send_json(HTTPStatus.OK, list_directory(project["path"], rel))
            except SecurityError as exc:
                self._send_error_json(HTTPStatus.FORBIDDEN, str(exc))
            return

        if path == "/api/explorer/file":
            pid_raw = query.get("project_id", [None])[0]
            rel = query.get("path", [""])[0]
            if not pid_raw or not pid_raw.isdigit():
                self._send_error_json(HTTPStatus.BAD_REQUEST, "Valid project_id is required.")
                return
            project = db.get_project(int(pid_raw))
            if not project:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Project not found.")
                return
            try:
                self._send_json(HTTPStatus.OK, read_source_file(project["path"], rel))
            except SecurityError as exc:
                self._send_error_json(HTTPStatus.FORBIDDEN, str(exc))
            return

        if path == "/api/explorer/diff":
            pid_raw = query.get("project_id", [None])[0]
            staged = query.get("staged", ["0"])[0] == "1"
            rel = query.get("path", [None])[0]
            if not pid_raw or not pid_raw.isdigit():
                self._send_error_json(HTTPStatus.BAD_REQUEST, "Valid project_id is required.")
                return
            project = db.get_project(int(pid_raw))
            if not project:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Project not found.")
                return
            try:
                self._send_json(HTTPStatus.OK, get_git_diff(project["path"], staged=staged, rel_path=rel or None))
            except SecurityError as exc:
                self._send_error_json(HTTPStatus.FORBIDDEN, str(exc))
            return

        # ── DevDesk v3.5 Studio Pro & Activity Timeline ──────────────────────
        if path == "/api/studio/drafts":
            pid_raw = query.get("project_id", [None])[0]
            pid = int(pid_raw) if pid_raw and pid_raw.isdigit() else None
            self._send_json(
                HTTPStatus.OK,
                {
                    "drafts": self.server.studio.list_drafts(project_id=pid, query=query.get("q", [None])[0]),
                    "doc_types": STUDIO_DOC_TYPES,
                },
            )
            return

        if path == "/api/activity":
            days_raw = query.get("days", ["30"])[0]
            days = max(1, min(int(days_raw) if days_raw.isdigit() else 30, 365))
            pid_raw = query.get("project_id", [None])[0]
            pid = int(pid_raw) if pid_raw and pid_raw.isdigit() else None
            projects = db.list_projects()
            git_map = self.server.git_cache.get_many([p["path"] for p in projects])
            res = aggregate_activity(
                db=db,
                v3=self.server.v3,
                ai_center=self.server.ai_center,
                studio=self.server.studio,
                git_map=git_map,
                days=days,
                project_id=pid,
                event_type=query.get("type", ["all"])[0],
                query=query.get("q", [None])[0],
            )
            self._send_json(HTTPStatus.OK, res)
            return

        # ── DevDesk v3.6 Diagnostics & Maintenance ───────────────────────────
        if path == "/api/diagnostics":
            self._send_json(
                HTTPStatus.OK,
                run_diagnostics(
                    db_path=self.server.db_path,
                    backup_dir=self.server.backup_dir,
                    port=self.server.server_port,
                    started_at=self.server.started_at,
                    db_schema_version=db.schema_version(),
                ),
            )
            return

        if path == "/api/settings":
            self._send_json(
                HTTPStatus.OK,
                {"settings": db.get_settings(), "version": APP_VERSION, "schema_version": SCHEMA_VERSION},
            )
            return

        if path == "/api/export":
            payload = build_json_export_payload(db.export_data())
            body = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="devdesk-v2-export.json"')
            self.send_header("Content-Length", str(len(body)))
            self._set_security_headers()
            self.end_headers()
            self.wfile.write(body)
            return

        self._send_error_json(HTTPStatus.NOT_FOUND, "API endpoint not found.")

    # ── API POST ─────────────────────────────────────────────────────────────

    def _handle_api_post(self, path: str) -> None:
        db = self.server.db
        try:
            body = self._read_json_body()
        except ValueError as exc:
            self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
            return

        if path == "/api/projects/discover":
            raw_dir = body.get("discovery_dir") or db.get_settings().get("discovery_dir", "")
            try:
                repos = discover_git_repositories(str(raw_dir))
            except SecurityError as exc:
                self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
                return
            added = updated = 0
            for repo in repos:
                _, created = db.create_or_update_discovered_project(
                    name=str(repo["name"]),
                    path=str(repo["path"]),
                    languages=list(repo["languages"]),  # type: ignore[arg-type]
                    frameworks=list(repo["frameworks"]),  # type: ignore[arg-type]
                )
                if created:
                    added += 1
                else:
                    updated += 1
            self.server.git_cache.invalidate()
            db.add_notification("Project discovery complete", f"{added} added, {updated} refreshed.", "success")
            projects = self._enrich_projects(db.list_projects(), force_refresh=True)
            self._send_json(HTTPStatus.OK, {"added": added, "updated": updated, "discovered": len(repos), "projects": projects})
            return

        if path == "/api/projects":
            try:
                resolved = validate_directory_path(str(body.get("path", "")), must_exist=True)
            except SecurityError as exc:
                self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
                return
            languages, frameworks = detect_stack(resolved)
            project, created = db.create_or_update_discovered_project(
                name=str(body.get("name") or resolved.name).strip() or resolved.name,
                path=str(resolved),
                languages=languages,
                frameworks=frameworks,
                description=str(body.get("description") or "").strip(),
            )
            project["git"] = self.server.git_cache.get(project["path"], force_refresh=True)
            project["exists"] = bool(project["git"].get("exists", False))
            self._send_json(HTTPStatus.CREATED if created else HTTPStatus.OK, {"project": project, "created": created})
            return

        m_open = re.fullmatch(r"/api/projects/(\d+)/open", path)
        if m_open:
            project = db.update_project(int(m_open.group(1)), {"last_opened_at": utc_now_iso()})
            if not project:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Project not found.")
                return
            self._send_json(HTTPStatus.OK, {"project": project})
            return

        m_action = re.fullmatch(r"/api/projects/(\d+)/action", path)
        if m_action:
            project = db.get_project(int(m_action.group(1)))
            if not project:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Project not found.")
                return
            action = str(body.get("action") or "")
            try:
                if action == "explorer":
                    open_in_explorer(project["path"])
                elif action == "powershell":
                    open_in_powershell(project["path"])
                else:
                    self._send_error_json(HTTPStatus.BAD_REQUEST, "Unsupported action.")
                    return
            except (SecurityError, OSError) as exc:
                self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
                return
            self._send_json(HTTPStatus.OK, {"ok": True, "action": action})
            return

        if path == "/api/storage/open":
            raw_path = str(body.get("path") or "")
            # Only permit opening paths inside registered projects
            try:
                target = validate_directory_path(raw_path, must_exist=True, allowed_roots=[Path(p["path"]) for p in db.list_projects()])
                open_in_explorer(str(target))
            except (SecurityError, OSError) as exc:
                self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
                return
            self._send_json(HTTPStatus.OK, {"ok": True})
            return

        m_ctx = re.fullmatch(r"/api/projects/(\d+)/context", path)
        if m_ctx:
            pid = int(m_ctx.group(1))
            project = db.get_project(pid)
            if not project:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Project not found.")
                return
            ctx = generate_ai_context(
                project=project,
                git_status=self.server.git_cache.get(project["path"], commit_limit=15),
                tasks=db.list_tasks(project_id=pid),
                sections=body.get("sections") if isinstance(body.get("sections"), dict) else None,
                max_chars=body.get("max_chars", 12000),
            )
            self._send_json(HTTPStatus.OK, ctx)
            return

        if path == "/api/handoffs/generate":
            pid_raw = body.get("project_id")
            if not pid_raw:
                self._send_error_json(HTTPStatus.BAD_REQUEST, "project_id is required.")
                return
            pid = int(pid_raw)
            project = db.get_project(pid)
            if not project:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Project not found.")
                return
            res = generate_handoff_prompt(
                project=project,
                git_status=self.server.git_cache.get(project["path"], commit_limit=15),
                tasks=db.list_tasks(project_id=pid),
                milestones=db.list_milestones(project_id=pid),
                agent_profile=str(body.get("agent_profile") or "antigravity"),
                handoff_type=str(body.get("handoff_type") or "continue"),
                sections=body.get("sections") if isinstance(body.get("sections"), dict) else None,
                extra_instructions=str(body.get("extra_instructions") or ""),
                output_requirements=str(body.get("output_requirements") or ""),
                extra_constraints=str(body.get("extra_constraints") or ""),
                compression_mode=str(body.get("compression_mode") or "standard"),
                max_chars=body.get("max_chars"),
            )
            saved = None
            if body.get("save_history"):
                saved = db.create_handoff_history(
                    {
                        "project_id": pid,
                        "project_name": project["name"],
                        "agent_profile": res["agent_profile"],
                        "handoff_type": res["handoff_type"],
                        "compression_mode": res["compression_mode"],
                        "prompt_markdown": res["markdown"],
                        "char_count": res["char_count"],
                        "approx_tokens": res["approx_tokens"],
                    }
                )
            secret_warnings = detect_likely_secrets(
                "\n".join(
                    [
                        str(body.get("extra_instructions") or ""),
                        str(body.get("output_requirements") or ""),
                        str(body.get("extra_constraints") or ""),
                        str(project.get("notes") or ""),
                    ]
                )
            )
            self._send_json(HTTPStatus.OK, {**res, "history_item": saved, "secret_warnings": secret_warnings})
            return

        if path == "/api/handoffs/templates":
            tpl = db.create_handoff_template(body)
            self._send_json(HTTPStatus.CREATED, {"template": tpl})
            return

        if path == "/api/commands":
            name = str(body.get("name") or "").strip()
            command = str(body.get("command") or "").strip()
            if not name or not command:
                self._send_error_json(HTTPStatus.BAD_REQUEST, "Name and command text are required.")
                return
            pid_raw = body.get("project_id")
            created = db.create_command(
                name=name,
                command=command,
                description=str(body.get("description") or ""),
                category=str(body.get("category") or "General"),
                project_id=int(pid_raw) if pid_raw not in (None, "", 0, "0") else None,
                favorite=bool(body.get("favorite", False)),
            )
            self._send_json(HTTPStatus.CREATED, {"command": created})
            return

        if path == "/api/tasks":
            title = str(body.get("title") or "").strip()
            pid_raw = body.get("project_id")
            if not title or pid_raw in (None, "", 0, "0"):
                self._send_error_json(HTTPStatus.BAD_REQUEST, "Project and task title are required.")
                return
            pid = int(pid_raw)
            if not db.get_project(pid):
                self._send_error_json(HTTPStatus.NOT_FOUND, "Project not found.")
                return
            mid_raw = body.get("milestone_id")
            created = db.create_task(
                project_id=pid,
                title=title,
                description=str(body.get("description") or ""),
                priority=str(body.get("priority") or "medium"),
                due_date=body.get("due_date") or None,
                milestone_id=int(mid_raw) if mid_raw not in (None, "", 0, "0") else None,
            )
            self._send_json(HTTPStatus.CREATED, {"task": created})
            return

        if path == "/api/milestones":
            title = str(body.get("title") or "").strip()
            pid_raw = body.get("project_id")
            if not title or not pid_raw:
                self._send_error_json(HTTPStatus.BAD_REQUEST, "Project and milestone title are required.")
                return
            created = db.create_milestone(
                project_id=int(pid_raw),
                title=title,
                description=str(body.get("description") or ""),
                target_date=body.get("target_date") or None,
                status=str(body.get("status") or "planned"),
            )
            self._send_json(HTTPStatus.CREATED, {"milestone": created})
            return

        if path == "/api/notes":
            title = str(body.get("title") or "").strip()
            if not title:
                self._send_error_json(HTTPStatus.BAD_REQUEST, "Note title is required.")
                return
            pid_raw = body.get("project_id")
            created = db.create_note(
                title=title,
                content=str(body.get("content") or ""),
                project_id=int(pid_raw) if pid_raw not in (None, "", 0, "0") else None,
                tags=body.get("tags") or [],
                is_pinned=bool(body.get("is_pinned", False)),
            )
            self._send_json(HTTPStatus.CREATED, {"note": created})
            return

        if path == "/api/sessions/start":
            pid_raw = body.get("project_id")
            sess = db.start_session(
                project_id=int(pid_raw) if pid_raw not in (None, "", 0, "0") else None,
                objective=str(body.get("objective") or ""),
                mode=str(body.get("mode") or "stopwatch"),
                planned_duration_sec=int(body.get("planned_duration_sec") or 0),
            )
            self._send_json(HTTPStatus.CREATED, {"session": sess})
            return

        m_sess_act = re.fullmatch(r"/api/sessions/(\d+)/(pause|resume|finish)", path)
        if m_sess_act:
            sid, act = int(m_sess_act.group(1)), m_sess_act.group(2)
            if act == "pause":
                res = db.pause_session(sid)
            elif act == "resume":
                res = db.resume_session(sid)
            else:
                res = db.finish_session(sid, notes=body.get("notes"))
            if not res:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Session not found or invalid state transition.")
                return
            self._send_json(HTTPStatus.OK, {"session": res})
            return

        if path == "/api/storage/scan":
            selected_ids = body.get("project_ids")
            projects = db.list_projects()
            if isinstance(selected_ids, list) and selected_ids:
                id_set = {int(i) for i in selected_ids}
                projects = [p for p in projects if p["id"] in id_set]

            def job_fn(progress_cb, cancel_event):
                items = scan_projects_storage(projects, progress_cb=progress_cb, cancel_event=cancel_event)
                if not cancel_event.is_set():
                    db.replace_storage_scans(items)
                    db.add_notification("Storage scan complete", f"Scanned {len(projects)} project(s), found {len(items)} artifact dirs.", "info")
                return {"count": len(items), "total_bytes": sum(i["size_bytes"] for i in items)}

            job, created = self.server.jobs.submit(kind="storage_scan", label="Developer Storage Scan", key="storage_scan", fn=job_fn)
            self._send_json(HTTPStatus.ACCEPTED, {"job": job, "created": created})
            return

        m_cancel = re.fullmatch(r"/api/jobs/([a-zA-Z0-9]+)/cancel", path)
        if m_cancel:
            ok = self.server.jobs.cancel(m_cancel.group(1))
            self._send_json(HTTPStatus.OK, {"cancelled": ok})
            return

        if path == "/api/notifications/read":
            db.mark_notifications_read()
            self._send_json(HTTPStatus.OK, {"ok": True})
            return

        if path == "/api/backups":
            retention = int(db.get_settings().get("backup_retention_count", 10))
            info = create_sqlite_backup(self.server.db_path, self.server.backup_dir, label="manual", retention=retention)
            db.add_notification("SQLite backup created", info["filename"], "success")
            self._send_json(HTTPStatus.CREATED, {"backup": info})
            return

        if path == "/api/backups/preview":
            try:
                report = validate_import_payload(body.get("payload"))
            except ValueError as exc:
                self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
                return
            self._send_json(HTTPStatus.OK, report)
            return

        if path == "/api/backups/restore":
            if not body.get("confirmed"):
                self._send_error_json(HTTPStatus.BAD_REQUEST, "Explicit confirmation required before restore.")
                return
            payload = body.get("payload")
            try:
                validate_import_payload(payload)
            except ValueError as exc:
                self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
                return
            # Automatic pre-restore SQLite backup
            pre = create_sqlite_backup(self.server.db_path, self.server.backup_dir, label="pre-restore", retention=20)
            restored = db.restore_from_json(payload)
            db.add_notification("Backup restored", f"Pre-restore backup saved: {pre['filename']}", "success")
            self._send_json(HTTPStatus.OK, {"restored": restored, "pre_restore_backup": pre})
            return

        if path == "/api/projects/rescan-stacks":
            updated_count = 0
            for p in db.list_projects():
                p_path = Path(p["path"])
                if p_path.exists() and p_path.is_dir():
                    langs, fws = detect_stack(p_path)
                    db.update_project(p["id"], {"languages": langs, "frameworks": fws})
                    updated_count += 1
            self._send_json(HTTPStatus.OK, {"updated": updated_count, "projects": self._enrich_projects(db.list_projects())})
            return

        if path == "/api/cache/refresh":
            self.server.git_cache.invalidate()
            projects = self._enrich_projects(db.list_projects(), force_refresh=True)
            self._send_json(HTTPStatus.OK, {"ok": True, "projects": projects})
            return

        if path == "/api/diagnostics/clear-cache":
            self.server.git_cache.invalidate()
            self._send_json(HTTPStatus.OK, {"ok": True})
            return

        if path == "/api/diagnostics/open-data":
            try:
                open_in_explorer(str(self.server.db_path.parent))
                self._send_json(HTTPStatus.OK, {"ok": True})
            except (SecurityError, OSError) as exc:
                self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
            return

        if path == "/api/diagnostics/verify-backup":
            fn = str(body.get("filename") or "")
            if not fn or "/" in fn or "\\" in fn or ".." in fn:
                self._send_error_json(HTTPStatus.BAD_REQUEST, "Invalid backup filename.")
                return
            target = (self.server.backup_dir / fn).resolve(strict=False)
            if not is_path_within(target, self.server.backup_dir.resolve(strict=False)):
                self._send_error_json(HTTPStatus.FORBIDDEN, "Path traversal blocked.")
                return
            self._send_json(HTTPStatus.OK, verify_backup_file(target))
            return

        # ── DevDesk v3.0 POST Endpoints ──────────────────────────────────────
        v3 = self.server.v3
        if path == "/api/agents/profiles":
            self._send_json(HTTPStatus.CREATED, {"profile": v3.upsert_agent_profile(body)})
            return
        if path == "/api/agents/tasks":
            self._send_json(HTTPStatus.CREATED, {"task": v3.create_agent_task(body)})
            return
        if path == "/api/quotas":
            self._send_json(HTTPStatus.CREATED, {"quota": v3.create_quota(body)})
            return
        if path == "/api/knowledge":
            self._send_json(HTTPStatus.CREATED, {"entry": v3.create_knowledge(body)})
            return
        if path == "/api/snippets":
            self._send_json(HTTPStatus.CREATED, {"snippet": v3.create_snippet(body)})
            return
        if path == "/api/journal":
            self._send_json(HTTPStatus.CREATED, {"entry": v3.create_journal(body)})
            return
        if path == "/api/workspaces":
            if not body.get("project_id"):
                self._send_error_json(HTTPStatus.BAD_REQUEST, "project_id is required.")
                return
            self._send_json(HTTPStatus.CREATED, {"workspace": v3.create_workspace(body)})
            return
        if path == "/api/ai-workflows":
            self._send_json(HTTPStatus.CREATED, {"workflow": self.server.ai_center.create_workflow(body)})
            return
        if path == "/api/ai-plans":
            self._send_json(HTTPStatus.CREATED, {"plan": self.server.ai_center.create_plan(body)})
            return
        m_pt = re.fullmatch(r"/api/ai-plans/(\d+)/tasks", path)
        if m_pt:
            self._send_json(HTTPStatus.CREATED, {"task": self.server.ai_center.add_plan_task(int(m_pt.group(1)), body)})
            return
        if path == "/api/studio/generate":
            pid_raw = body.get("project_id")
            if not pid_raw:
                self._send_error_json(HTTPStatus.BAD_REQUEST, "project_id is required.")
                return
            pid = int(pid_raw)
            project = db.get_project(pid)
            if not project:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Project not found.")
                return
            git_st = self.server.git_cache.get(project["path"])
            intel = inspect_project_intelligence(project, git_st)
            profile = db.get_portfolio_profile(pid)
            done = [t for t in db.list_tasks(project_id=pid) if t.get("status") == "completed"]
            content = generate_studio_document(
                doc_type=str(body.get("doc_type") or "github_readme"),
                project=project,
                profile=profile,
                intel=intel,
                completed_tasks=done,
                recent_commits=git_st.get("recent_commits") or [],
            )
            self._send_json(HTTPStatus.OK, {"content_markdown": content, "char_count": len(content), "approx_tokens": max(1, round(len(content) / 4)) if content else 0})
            return

        if path == "/api/studio/drafts":
            self._send_json(HTTPStatus.CREATED, {"draft": self.server.studio.create_draft(body)})
            return

        if path == "/api/explorer/search":
            pid_raw = body.get("project_id")
            if not pid_raw:
                self._send_error_json(HTTPStatus.BAD_REQUEST, "project_id is required.")
                return
            project = db.get_project(int(pid_raw))
            if not project:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Project not found.")
                return
            try:
                exts = body.get("extensions") if isinstance(body.get("extensions"), list) else None
                res = search_project_text(
                    project["path"],
                    str(body.get("query") or ""),
                    case_sensitive=bool(body.get("case_sensitive", False)),
                    extensions=exts,
                    path_filter=str(body.get("path_filter") or ""),
                )
                self._send_json(HTTPStatus.OK, res)
            except (ValueError, SecurityError) as exc:
                self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
            return
        m_wlaunch = re.fullmatch(r"/api/workspaces/(\d+)/launch", path)
        if m_wlaunch:
            wid = int(m_wlaunch.group(1))
            ws = next((w for w in v3.list_workspaces() if w["id"] == wid), None)
            if not ws:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Workspace not found.")
                return
            res = launch_workspace_components(
                ws["project_path"],
                open_explorer=bool(ws["open_explorer"]),
                open_powershell=bool(ws["open_powershell"]),
                open_editor=bool(ws["open_editor"]),
                editor_id=body.get("editor_id"),
            )
            v3.mark_workspace_launched(wid)
            self._send_json(HTTPStatus.OK, res)
            return

        self._send_error_json(HTTPStatus.NOT_FOUND, "API endpoint not found.")

    # ── API PATCH / PUT ──────────────────────────────────────────────────────

    def _handle_api_patch(self, path: str) -> None:
        db = self.server.db
        try:
            body = self._read_json_body()
        except ValueError as exc:
            self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
            return

        m_proj = re.fullmatch(r"/api/projects/(\d+)", path)
        if m_proj:
            updated = db.update_project(int(m_proj.group(1)), body)
            if not updated:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Project not found.")
                return
            updated["git"] = self.server.git_cache.get(updated["path"])
            updated["exists"] = bool(updated["git"].get("exists", False))
            self._send_json(HTTPStatus.OK, {"project": updated})
            return

        m_port = re.fullmatch(r"/api/projects/(\d+)/portfolio", path)
        if m_port:
            pid = int(m_port.group(1))
            project = db.get_project(pid)
            if not project:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Project not found.")
                return
            profile = db.save_portfolio_profile(pid, body)
            intel = inspect_project_intelligence(project, self.server.git_cache.get(project["path"]))
            self._send_json(HTTPStatus.OK, {"profile": profile, "templates": build_portfolio_templates(project, profile, intel)})
            return

        m_cmd = re.fullmatch(r"/api/commands/(\d+)", path)
        if m_cmd:
            updated = db.update_command(int(m_cmd.group(1)), body)
            if not updated:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Command not found.")
                return
            self._send_json(HTTPStatus.OK, {"command": updated})
            return

        m_task = re.fullmatch(r"/api/tasks/(\d+)", path)
        if m_task:
            tid = int(m_task.group(1))
            if "board_status" in body and len(body) == 1:
                updated = self.server.v3.update_task_board_status(tid, str(body["board_status"]))
            else:
                updated = db.update_task(tid, body)
                if updated and "board_status" in body:
                    updated = self.server.v3.update_task_board_status(tid, str(body["board_status"]))
            if not updated:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Task not found.")
                return
            self._send_json(HTTPStatus.OK, {"task": updated})
            return

        # ── DevDesk v3.0 PATCH Endpoints ─────────────────────────────────────
        v3 = self.server.v3
        m_at = re.fullmatch(r"/api/agents/tasks/(\d+)", path)
        if m_at:
            upd = v3.update_agent_task(int(m_at.group(1)), body)
            if not upd:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Agent task not found.")
                return
            self._send_json(HTTPStatus.OK, {"task": upd})
            return
        m_q = re.fullmatch(r"/api/quotas/(\d+)", path)
        if m_q:
            upd = v3.update_quota(int(m_q.group(1)), body)
            if not upd:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Quota not found.")
                return
            self._send_json(HTTPStatus.OK, {"quota": upd})
            return
        m_kb = re.fullmatch(r"/api/knowledge/(\d+)", path)
        if m_kb:
            upd = v3.update_knowledge(int(m_kb.group(1)), body)
            if not upd:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Knowledge entry not found.")
                return
            self._send_json(HTTPStatus.OK, {"entry": upd})
            return
        m_sn = re.fullmatch(r"/api/snippets/(\d+)", path)
        if m_sn:
            upd = v3.update_snippet(int(m_sn.group(1)), body)
            if not upd:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Snippet not found.")
                return
            self._send_json(HTTPStatus.OK, {"snippet": upd})
            return
        m_wf = re.fullmatch(r"/api/ai-workflows/(\d+)", path)
        if m_wf:
            upd = self.server.ai_center.update_workflow(int(m_wf.group(1)), body)
            if not upd:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Workflow not found.")
                return
            self._send_json(HTTPStatus.OK, {"workflow": upd})
            return
        m_pt_u = re.fullmatch(r"/api/ai-plan-tasks/(\d+)", path)
        if m_pt_u:
            upd = self.server.ai_center.update_plan_task(int(m_pt_u.group(1)), body)
            if not upd:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Plan task not found.")
                return
            self._send_json(HTTPStatus.OK, {"task": upd})
            return
        m_dr = re.fullmatch(r"/api/studio/drafts/(\d+)", path)
        if m_dr:
            upd = self.server.studio.update_draft(int(m_dr.group(1)), body)
            if not upd:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Draft not found.")
                return
            self._send_json(HTTPStatus.OK, {"draft": upd})
            return

        m_ms = re.fullmatch(r"/api/milestones/(\d+)", path)
        if m_ms:
            updated = db.update_milestone(int(m_ms.group(1)), body)
            if not updated:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Milestone not found.")
                return
            self._send_json(HTTPStatus.OK, {"milestone": updated})
            return

        m_note = re.fullmatch(r"/api/notes/(\d+)", path)
        if m_note:
            updated = db.update_note(int(m_note.group(1)), body)
            if not updated:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Note not found.")
                return
            self._send_json(HTTPStatus.OK, {"note": updated})
            return

        m_sess = re.fullmatch(r"/api/sessions/(\d+)", path)
        if m_sess:
            updated = db.update_session(int(m_sess.group(1)), body)
            if not updated:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Session not found.")
                return
            self._send_json(HTTPStatus.OK, {"session": updated})
            return

        m_hof = re.fullmatch(r"/api/handoffs/history/(\d+)", path)
        if m_hof:
            updated = db.update_handoff_report(int(m_hof.group(1)), body)
            if not updated:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Handoff history item not found.")
                return
            self._send_json(HTTPStatus.OK, {"history_item": updated})
            return

        if path == "/api/settings":
            clean: dict[str, Any] = {}
            if "display_name" in body and isinstance(body["display_name"], str):
                clean["display_name"] = body["display_name"].strip()[:80] or "Suyash"
            if "discovery_dir" in body and isinstance(body["discovery_dir"], str):
                raw_dir = body["discovery_dir"].strip()
                if raw_dir:
                    try:
                        clean["discovery_dir"] = str(validate_directory_path(raw_dir, must_exist=True))
                    except SecurityError as exc:
                        self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
                        return
            if "theme" in body and body["theme"] in VALID_THEMES:
                clean["theme"] = body["theme"]
            if "accent" in body and body["accent"] in VALID_ACCENTS:
                clean["accent"] = body["accent"]
            if "custom_accent" in body:
                clean["custom_accent"] = validate_hex_color(body["custom_accent"])
            if "refresh_interval_sec" in body:
                try:
                    clean["refresh_interval_sec"] = max(15, min(int(body["refresh_interval_sec"]), 3600))
                except (TypeError, ValueError):
                    pass
            if "focus_duration_min" in body:
                try:
                    clean["focus_duration_min"] = max(5, min(int(body["focus_duration_min"]), 120))
                except (TypeError, ValueError):
                    pass
            if "break_duration_min" in body:
                try:
                    clean["break_duration_min"] = max(1, min(int(body["break_duration_min"]), 60))
                except (TypeError, ValueError):
                    pass
            if "backup_retention_count" in body:
                try:
                    clean["backup_retention_count"] = max(1, min(int(body["backup_retention_count"]), 50))
                except (TypeError, ValueError):
                    pass
            if "density" in body and body["density"] in ("comfortable", "compact"):
                clean["density"] = body["density"]
            if "startup_mode" in body and body["startup_mode"] in ("restore", "overview"):
                clean["startup_mode"] = body["startup_mode"]
            if "focus_sound" in body:
                clean["focus_sound"] = bool(body["focus_sound"])
            if "sysmon_interval_sec" in body:
                try:
                    clean["sysmon_interval_sec"] = max(2, min(int(body["sysmon_interval_sec"]), 30))
                except (TypeError, ValueError):
                    pass
            if "dashboard_widget_order" in body and isinstance(body["dashboard_widget_order"], list):
                valid = [w for w in body["dashboard_widget_order"] if w in DEFAULT_DASHBOARD_WIDGET_ORDER]
                for w in DEFAULT_DASHBOARD_WIDGET_ORDER:
                    if w not in valid:
                        valid.append(w)
                clean["dashboard_widget_order"] = valid
            if "sidebar_collapsed" in body:
                clean["sidebar_collapsed"] = bool(body["sidebar_collapsed"])
            if "dashboard_widgets" in body and isinstance(body["dashboard_widgets"], dict):
                merged = dict(db.get_settings().get("dashboard_widgets", DEFAULT_DASHBOARD_WIDGETS))
                for k, v in body["dashboard_widgets"].items():
                    if k in DEFAULT_DASHBOARD_WIDGETS:
                        merged[k] = bool(v)
                clean["dashboard_widgets"] = merged
            self._send_json(HTTPStatus.OK, {"settings": db.update_settings(clean)})
            return

        self._send_error_json(HTTPStatus.NOT_FOUND, "API endpoint not found.")

    # ── API DELETE ───────────────────────────────────────────────────────────

    def _handle_api_delete(self, path: str) -> None:
        db = self.server.db

        for pattern, fn, label in (
            (r"/api/projects/(\d+)", db.delete_project, "Project"),
            (r"/api/commands/(\d+)", db.delete_command, "Command"),
            (r"/api/tasks/(\d+)", db.delete_task, "Task"),
            (r"/api/milestones/(\d+)", db.delete_milestone, "Milestone"),
            (r"/api/notes/(\d+)", db.delete_note, "Note"),
            (r"/api/sessions/(\d+)", db.delete_session, "Session"),
            (r"/api/handoffs/templates/(\d+)", db.delete_handoff_template, "Template"),
            (r"/api/handoffs/history/(\d+)", db.delete_handoff_history, "Handoff"),
            (r"/api/agents/tasks/(\d+)", self.server.v3.delete_agent_task, "Agent task"),
            (r"/api/quotas/(\d+)", self.server.v3.delete_quota, "Quota"),
            (r"/api/knowledge/(\d+)", self.server.v3.delete_knowledge, "Knowledge entry"),
            (r"/api/snippets/(\d+)", self.server.v3.delete_snippet, "Snippet"),
            (r"/api/journal/(\d+)", self.server.v3.delete_journal, "Journal entry"),
            (r"/api/workspaces/(\d+)", self.server.v3.delete_workspace, "Workspace"),
            (r"/api/ai-workflows/(\d+)", self.server.ai_center.delete_workflow, "AI workflow"),
            (r"/api/ai-plans/(\d+)", self.server.ai_center.delete_plan, "AI session plan"),
            (r"/api/ai-plan-tasks/(\d+)", self.server.ai_center.delete_plan_task, "AI plan task"),
            (r"/api/studio/drafts/(\d+)", self.server.studio.delete_draft, "Portfolio draft"),
        ):
            m = re.fullmatch(pattern, path)
            if m:
                rid = int(m.group(1))
                if not fn(rid):
                    self._send_error_json(HTTPStatus.NOT_FOUND, f"{label} not found.")
                    return
                if label == "Project":
                    self.server.git_cache.invalidate()
                self._send_json(HTTPStatus.OK, {"deleted": True, "id": rid})
                return

        m_bkp = re.fullmatch(r"/api/backups/([^/]+)", path)
        if m_bkp:
            try:
                ok = delete_backup_file(unquote(m_bkp.group(1)), self.server.backup_dir)
            except SecurityError as exc:
                self._send_error_json(HTTPStatus.BAD_REQUEST, str(exc))
                return
            if not ok:
                self._send_error_json(HTTPStatus.NOT_FOUND, "Backup not found.")
                return
            self._send_json(HTTPStatus.OK, {"deleted": True})
            return

        self._send_error_json(HTTPStatus.NOT_FOUND, "API endpoint not found.")


def create_server(
    host: str = "127.0.0.1",
    port: int = 0,
    db_path: Path | str = DEFAULT_DB_PATH,
    backup_dir: Path | str = DEFAULT_BACKUP_DIR,
    instance_nonce: str | None = None,
) -> DevDeskServer:
    return DevDeskServer(
        (host, port),
        db_path=db_path,
        backup_dir=backup_dir,
        instance_nonce=instance_nonce,
    )
