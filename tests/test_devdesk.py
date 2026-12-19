"""Automated unittest suite for DevDesk v2.0 backend, migrations, security, and API."""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from backend.backup import create_sqlite_backup, validate_import_payload
from backend.context_gen import build_directory_tree, generate_ai_context
from backend.db import Database
from backend.discovery import detect_stack, discover_git_repositories
from backend.git_service import get_repo_status_uncached
from backend.handoff import generate_handoff_prompt
from backend.intelligence import build_portfolio_templates, inspect_project_intelligence
from backend.jobs import JobManager
from backend.security import (
    SecurityError,
    is_allowed_origin,
    is_path_within,
    is_sensitive_filename,
    redact_remote_url,
    validate_directory_path,
    validate_hex_color,
)
from backend.server import create_server
from backend.storage import scan_projects_storage
from backend.sysmon import get_system_snapshot


def _init_temp_repo(path: Path, *, with_commit: bool = True, dirty: bool = False) -> None:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init"], cwd=str(path), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@devdesk.local"], cwd=str(path), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "DevDesk Test"], cwd=str(path), check=True, capture_output=True)
    (path / "README.md").write_text("# Sample Project\n\n## Installation\nRun it.\n", encoding="utf-8")
    (path / "LICENSE").write_text("MIT", encoding="utf-8")
    (path / "pyproject.toml").write_text('[project]\nname = "sample"\ndependencies = ["fastapi"]\n', encoding="utf-8")
    (path / "tests").mkdir(exist_ok=True)
    if with_commit:
        subprocess.run(["git", "add", "."], cwd=str(path), check=True, capture_output=True)
        subprocess.run(["git", "commit", "-m", "Initial commit"], cwd=str(path), check=True, capture_output=True)
    if dirty:
        (path / "untracked.txt").write_text("draft", encoding="utf-8")
        (path / "README.md").write_text("# Sample Project\n\nModified.", encoding="utf-8")


class SecurityTests(unittest.TestCase):
    def test_redact_remote_url(self) -> None:
        self.assertEqual(redact_remote_url("https://user:supersecret@github.com/org/repo.git"), "https://***@github.com/org/repo.git")
        self.assertEqual(redact_remote_url("https://github.com/org/repo.git?token=abc123"), "https://github.com/org/repo.git")
        self.assertEqual(redact_remote_url("git@github.com:org/repo.git"), "git@github.com:org/repo.git")

    def test_sensitive_filename_detection(self) -> None:
        for name in (".env", ".env.local", "credentials.json", "id_rsa", "server.key", "cert.pem"):
            self.assertTrue(is_sensitive_filename(name))
        for name in ("README.md", "app.py", "index.html", "tokens.css"):
            self.assertFalse(is_sensitive_filename(name))

    def test_path_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            child = root / "child"
            child.mkdir()
            self.assertTrue(is_path_within(child, root))
            self.assertEqual(validate_directory_path(str(child), allowed_roots=[root]), child.resolve())
            with self.assertRaises(SecurityError):
                validate_directory_path(str(root.parent), allowed_roots=[root])
            with self.assertRaises(SecurityError):
                validate_directory_path("C:\\bad\x00path", must_exist=False)

    def test_origin_and_hex_validation(self) -> None:
        self.assertTrue(is_allowed_origin("http://127.0.0.1:4173", 4173))
        self.assertFalse(is_allowed_origin("https://evil.example.com", 4173))
        self.assertEqual(validate_hex_color("#38bdf8"), "#38BDF8")
        self.assertEqual(validate_hex_color("invalid"), "#818CF8")


class MigrationAndPreservationTests(unittest.TestCase):
    def test_migrate_real_v1_backup_copy(self) -> None:
        backup_src = Path("data/backups/devdesk-pre-v2-backup.db")
        if not backup_src.exists():
            self.skipTest("v1 backup fixture not present")
        with tempfile.TemporaryDirectory() as tmp:
            copy_db = Path(tmp) / "migrated.db"
            shutil.copy2(backup_src, copy_db)
            src_conn = sqlite3.connect(str(backup_src))
            before_projects = src_conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
            before_commands = src_conn.execute("SELECT COUNT(*) FROM commands").fetchone()[0]
            src_conn.close()

            db = Database(copy_db)
            self.assertEqual(db.schema_version(), 5)
            self.assertEqual(len(db.list_projects()), before_projects)
            self.assertEqual(len(db.list_commands()), before_commands)
            # Re-running initialization is idempotent
            db2 = Database(copy_db)
            self.assertEqual(db2.migrations_applied, [])

    def test_v33_ai_productivity_center(self) -> None:
        from backend.ai_center import AICenterRepository
        from backend.db_v3 import V3Repository

        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "v33.db")
            v3 = V3Repository(db)
            aic = AICenterRepository(db, v3)

            # Create linked workflow (auto-creates handoff + agent task)
            wf = aic.create_workflow(
                {
                    "agent_id": "antigravity",
                    "task_type": "feature",
                    "objective": "Add quota planner",
                    "prompt_markdown": "# Task\nBuild planner",
                    "quota_before": 20.0,
                    "create_handoff": True,
                    "create_agent_task": True,
                }
            )
            self.assertIsNotNone(wf["handoff_id"])
            self.assertIsNotNone(wf["agent_task_id"])

            # Update status + record quota_after + completion report
            wf2 = aic.update_workflow(
                wf["id"],
                {
                    "status": "completed",
                    "quota_after": 17.5,
                    "completion_report": "<script>alert(1)</script>Done",
                    "verified_results": "All tests pass",
                    "next_steps": "Release notes",
                },
            )
            self.assertEqual(wf2["estimated_consumption"], 2.5)
            self.assertEqual(wf2["status"], "completed")

            # Follow-up workflow chain
            fu = aic.create_workflow({"agent_id": "antigravity", "objective": "Write release notes", "parent_workflow_id": wf["id"]})
            self.assertEqual(fu["parent_workflow_id"], wf["id"])

            # Quota delta & estimated remaining tasks
            q = v3.create_quota({"service_name": "Antigravity", "usage_percent": 80})
            v3.update_quota(q["id"], {"usage_percent": 85})
            enriched = aic.enrich_quotas(v3.list_quotas())[0]
            self.assertEqual(enriched["avg_snapshot_delta_pct"], 5.0)
            self.assertEqual(enriched["remaining_percent"], 15.0)
            self.assertEqual(enriched["est_remaining_tasks"], 3)

            # Session planner budget warnings & actuals
            plan = aic.create_plan({"name": "Sprint", "agent_id": "antigravity", "remaining_quota": 10, "quota_unit": "%", "time_budget_min": 60})
            t1 = aic.add_plan_task(plan["id"], {"title": "Task A", "est_quota": 7, "est_duration_min": 40})
            aic.add_plan_task(plan["id"], {"title": "Task B", "est_quota": 6, "est_duration_min": 30})
            loaded = aic.list_plans()[0]
            self.assertEqual(len(loaded["warnings"]), 2)
            aic.update_plan_task(t1["id"], {"status": "completed", "actual_quota": 5, "actual_duration_min": 35})
            loaded2 = aic.list_plans()[0]
            self.assertEqual(loaded2["completed_tasks"], 1)
            self.assertEqual(loaded2["actual_quota_used"], 5.0)

            # Universal search & export completeness
            hits = db.universal_search("Add quota planner")
            self.assertTrue(any(h["kind"] == "workflow" for h in hits))
            exp = db.export_data()
            for key in ("ai_workflows", "ai_session_plans", "ai_plan_tasks"):
                self.assertIn(key, exp)

    def test_v3_end_to_end_apis(self) -> None:
        from backend.deps_inspector import inspect_project_dependencies
        from backend.env_inspector import inspect_environment
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj_dir = root / "app"
            _init_temp_repo(proj_dir)
            (proj_dir / "package.json").write_text('{"dependencies":{"express":"^4.18.0"},"devDependencies":{"vitest":"^1.0.0"}}', encoding="utf-8")
            deps = inspect_project_dependencies({"id": 1, "name": "app", "path": str(proj_dir)})
            self.assertEqual(len(deps["manifests"]), 2)
            env = inspect_environment()
            self.assertGreaterEqual(env["installed_count"], 1)

            db = Database(root / "v3.db")
            from backend.db_v3 import V3Repository
            v3 = V3Repository(db)
            self.assertGreaterEqual(len(v3.list_agent_profiles()), 7)
            at = v3.create_agent_task({"agent_id": "antigravity", "objective": "Build v3", "status": "planned"})
            self.assertEqual(at["status"], "planned")
            self.assertEqual(v3.update_agent_task(at["id"], {"status": "completed"})["status"], "completed")

            q = v3.create_quota({"service_name": "Antigravity", "usage_percent": 30})
            self.assertEqual(len(q["snapshots"]), 1)
            q2 = v3.update_quota(q["id"], {"usage_percent": 85})
            self.assertTrue(q2["is_low"])
            self.assertEqual(len(q2["snapshots"]), 2)

            kb = v3.create_knowledge({"title": "ADR 1", "category": "Architecture Decision", "content": "Use stdlib."})
            self.assertEqual(len(v3.list_knowledge(query="ADR")), 1)
            self.assertTrue(v3.delete_knowledge(kb["id"]))

            sn = v3.create_snippet({"title": "Hello", "language": "python", "code": "print(1)"})
            self.assertEqual(len(v3.list_snippets(language="python")), 1)
            self.assertTrue(v3.delete_snippet(sn["id"]))

            j = v3.create_journal({"work_completed": "Shipped v3.0", "tags": "release"})
            self.assertEqual(v3.weekly_journal_summary()["entry_count"], 1)
            self.assertTrue(v3.delete_journal(j["id"]))

            proj, _ = db.create_or_update_discovered_project(name="app", path=str(proj_dir), languages=["Python"], frameworks=[])
            t = db.create_task(project_id=proj["id"], title="Kanban test")
            upd = v3.update_task_board_status(t["id"], "in_progress")
            self.assertEqual(upd["board_status"], "in_progress")
            upd2 = v3.update_task_board_status(t["id"], "completed")
            self.assertEqual(upd2["status"], "completed")

            # Verify v3 export includes ALL v3 tables
            exp = db.export_data()
            for key in ("agent_profiles", "agent_tasks", "ai_quotas", "knowledge_entries", "snippets", "journal_entries", "workspaces"):
                self.assertIn(key, exp)

            # Verify universal search covers v3 tables
            v3.create_knowledge({"title": "UniqueSearchTokenKB", "content": "Details"})
            hits = db.universal_search("UniqueSearchTokenKB")
            self.assertTrue(any(h["kind"] == "knowledge" for h in hits))


class DiscoveryGitAndStorageTests(unittest.TestCase):
    def test_discover_git_and_intelligence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo_clean = root / "alpha"
            repo_dirty = root / "beta"
            (root / "plain_folder").mkdir()
            _init_temp_repo(repo_clean)
            _init_temp_repo(repo_dirty, dirty=True)

            found = discover_git_repositories(str(root))
            self.assertEqual([r["name"] for r in found], ["alpha", "beta"])
            langs, fws = detect_stack(repo_clean)
            self.assertIn("Python", langs)
            self.assertIn("FastAPI", fws)

            st_clean = get_repo_status_uncached(str(repo_clean))
            self.assertTrue(st_clean["is_git"])
            self.assertFalse(st_clean["needs_attention"])
            self.assertIsNotNone(st_clean["inactivity_days"])

            st_dirty = get_repo_status_uncached(str(repo_dirty))
            self.assertTrue(st_dirty["needs_attention"])

            intel = inspect_project_intelligence({"name": "alpha", "path": str(repo_clean), "description": "Demo"}, st_clean)
            self.assertTrue(intel["checks"]["readme"])
            self.assertTrue(intel["checks"]["license"])
            self.assertTrue(intel["checks"]["tests_dir"])
            tpls = build_portfolio_templates({"name": "alpha", "objective": "Test"}, {}, intel)
            self.assertIn("alpha", tpls["github_description"])

    def test_storage_scan_avoids_double_counting(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "web"
            nm = proj / "node_modules"
            nested_nm = nm / "pkg" / "node_modules"
            nested_nm.mkdir(parents=True)
            (nm / "a.js").write_bytes(b"x" * 100)
            (nested_nm / "b.js").write_bytes(b"y" * 50)
            res = scan_projects_storage([{"id": 1, "name": "web", "path": str(proj)}])
            # Nested node_modules must NOT be reported separately (no double counting)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0]["artifact_name"], "node_modules")
            self.assertEqual(res[0]["size_bytes"], 150)

    def test_system_monitor_snapshot(self) -> None:
        snap = get_system_snapshot("C:\\")
        self.assertIn("memory", snap)
        self.assertIn("disk", snap)
        self.assertIn("timestamp", snap)
        self.assertIn("hardware", snap)
        # Verify 64-bit Windows process RAM fix returns a real positive byte count
        if snap["devdesk_memory_bytes"] is not None:
            self.assertGreater(snap["devdesk_memory_bytes"], 1_000_000)

    def test_devdesk_nested_stack_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "backend").mkdir()
            (root / "backend" / "server.py").write_text("print(1)", encoding="utf-8")
            (root / "frontend" / "js").mkdir(parents=True)
            (root / "frontend" / "js" / "app.js").write_text("console.log(1)", encoding="utf-8")
            (root / "frontend" / "styles").mkdir(parents=True)
            (root / "frontend" / "styles" / "tokens.css").write_text("body{}", encoding="utf-8")
            langs, _ = detect_stack(root)
            self.assertIn("Python", langs)
            self.assertIn("JavaScript", langs)
            self.assertIn("HTML/CSS", langs)

    def test_secret_warning_heuristic_and_local_date(self) -> None:
        from datetime import datetime as real_datetime, timedelta, timezone
        from unittest.mock import patch
        from backend.security import detect_likely_secrets
        from backend.server import _commit_local_date

        self.assertTrue(detect_likely_secrets("token: ghp_1234567890abcdefghijklmnop"))
        self.assertEqual(detect_likely_secrets("Normal description of a Python app"), [])

        sample_ist = "2026-12-20T01:30:00+05:30"
        sample_utc = "2026-12-19T20:00:00+00:00"
        ist_tz = timezone(timedelta(hours=5, minutes=30))

        # Matches current machine's local timezone semantics
        self.assertEqual(
            _commit_local_date(sample_ist),
            real_datetime.fromisoformat(sample_ist).astimezone().date().isoformat(),
        )

        # Explicit deterministic timezone-boundary checks (UTC vs IST)
        class _FixedTzDatetime(real_datetime):
            _target_tz = timezone.utc

            def astimezone(self, tz=None):
                return super().astimezone(self._target_tz if tz is None else tz)

        _FixedTzDatetime._target_tz = timezone.utc
        with patch("backend.server.datetime", _FixedTzDatetime):
            self.assertEqual(_commit_local_date(sample_ist), "2026-12-19")
            self.assertEqual(_commit_local_date(sample_utc), "2026-12-19")

        _FixedTzDatetime._target_tz = ist_tz
        with patch("backend.server.datetime", _FixedTzDatetime):
            self.assertEqual(_commit_local_date(sample_ist), "2026-12-20")
            self.assertEqual(_commit_local_date(sample_utc), "2026-12-20")

        # Naive ISO and empty input handling
        self.assertEqual(_commit_local_date("2026-12-20T01:30:00"), "2026-12-20")
        self.assertEqual(_commit_local_date(""), "")


class HandoffAndJobsTests(unittest.TestCase):
    def test_handoff_compression_and_exclusions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "h_repo"
            _init_temp_repo(repo)
            (repo / ".env").write_text("API_SECRET=ULTRA_SECRET", encoding="utf-8")
            (repo / "src").mkdir()
            (repo / "src" / "secret_code.py").write_text("DO_NOT_LEAK = 42", encoding="utf-8")

            res = generate_handoff_prompt(
                project={
                    "name": "h_repo",
                    "path": str(repo),
                    "constraints": "Zero external dependencies.",
                    "next_step": "Finish verification.",
                    "notes": "X" * 3000,
                },
                git_status=get_repo_status_uncached(str(repo)),
                tasks=[{"title": "Add unit tests", "priority": "high", "status": "pending"}],
                agent_profile="antigravity",
                handoff_type="feature",
                compression_mode="concise",
                max_chars=2500,
            )
            md = res["markdown"]
            self.assertLessEqual(len(md), 2600)
            self.assertIn("Zero external dependencies.", md)
            self.assertIn("Finish verification.", md)
            self.assertNotIn("ULTRA_SECRET", md)
            self.assertNotIn("DO_NOT_LEAK", md)

    def test_job_manager_dedup_and_cancel(self) -> None:
        jm = JobManager(max_workers=2)
        try:
            def slow(progress_cb, cancel_event):
                for i in range(10):
                    if cancel_event.is_set():
                        return "cancelled"
                    progress_cb(i / 10, "working")
                    time.sleep(0.05)
                return "ok"

            j1, created1 = jm.submit(kind="test", label="Slow", key="same_key", fn=slow)
            j2, created2 = jm.submit(kind="test", label="Slow", key="same_key", fn=slow)
            self.assertTrue(created1)
            self.assertFalse(created2)
            self.assertEqual(j1["id"], j2["id"])
            self.assertTrue(jm.cancel(j1["id"]))
        finally:
            jm.shutdown()


class BackupAndApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmp.name)
        self.db_path = self.tmp_path / "test.db"
        self.bkp_dir = self.tmp_path / "backups"
        self.repo_path = self.tmp_path / "demo_repo"
        _init_temp_repo(self.repo_path)

        self.server = create_server("127.0.0.1", 0, db_path=self.db_path, backup_dir=self.bkp_dir)
        self.port = self.server.server_port
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.csrf = self.server.csrf_token
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.jobs.shutdown()
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def _req(self, method: str, path: str, body: dict | None = None, *, include_csrf: bool = True, origin: str | None = None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if include_csrf and method != "GET":
            headers["X-DevDesk-CSRF"] = self.csrf
        if origin:
            headers["Origin"] = origin
        req = urllib.request.Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_csrf_and_origin_enforcement(self) -> None:
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._req("POST", "/api/commands", {"name": "X", "command": "echo x"}, include_csrf=False)
        self.assertEqual(ctx.exception.code, 403)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._req("GET", "/api/health", origin="https://malicious.example")
        self.assertEqual(ctx.exception.code, 403)

    def test_static_traversal_blocked(self) -> None:
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(f"{self.base_url}/../backend/config.py", timeout=5)
        self.assertEqual(ctx.exception.code, 404)

    def test_v2_workflows_end_to_end(self) -> None:
        _, health = self._req("GET", "/api/health")
        self.assertEqual(health["version"], "4.0.0")
        self.assertEqual(health["schema_version"], 5)

        # Add project
        st, pr = self._req("POST", "/api/projects", {"path": str(self.repo_path), "name": "Demo"})
        self.assertEqual(st, 201)
        pid = pr["project"]["id"]

        # Create milestone & linked task
        st, ms = self._req("POST", "/api/milestones", {"project_id": pid, "title": "MVP"})
        self.assertEqual(st, 201)
        mid = ms["milestone"]["id"]
        st, tk = self._req("POST", "/api/tasks", {"project_id": pid, "title": "Ship", "priority": "high", "milestone_id": mid})
        tid = tk["task"]["id"]
        self._req("PATCH", f"/api/tasks/{tid}", {"status": "completed"})
        _, ms_list = self._req("GET", f"/api/milestones?project_id={pid}")
        self.assertEqual(ms_list["milestones"][0]["progress_pct"], 100)

        # Focus session lifecycle
        st, sess = self._req("POST", "/api/sessions/start", {"project_id": pid, "objective": "Code", "mode": "stopwatch"})
        self.assertEqual(st, 201)
        sid = sess["session"]["id"]
        self._req("POST", f"/api/sessions/{sid}/pause", {})
        self._req("POST", f"/api/sessions/{sid}/resume", {})
        self._req("POST", f"/api/sessions/{sid}/finish", {"notes": "Done"})

        # Handoff generate + history + report import
        st, hf = self._req("POST", "/api/handoffs/generate", {"project_id": pid, "agent_profile": "antigravity", "handoff_type": "review", "save_history": True})
        self.assertEqual(st, 200)
        hid = hf["history_item"]["id"]
        st, hr = self._req("PATCH", f"/api/handoffs/history/{hid}", {"agent_report": "All good", "test_results_note": "Passed"})
        self.assertEqual(hr["history_item"]["test_results_note"], "Passed")

        # Universal search
        _, sr = self._req("GET", "/api/search?q=Demo")
        self.assertTrue(any(r["kind"] == "project" for r in sr["results"]))

        # Analytics & Backup
        _, an = self._req("GET", "/api/analytics")
        self.assertEqual(an["projects_total"], 1)
        st, bkp = self._req("POST", "/api/backups", {})
        self.assertEqual(st, 201)
        self.assertTrue(Path(bkp["backup"]["path"]).exists())

        # Backup import validation rejects malformed payloads
        with self.assertRaises(ValueError):
            validate_import_payload({"bad": "data"})


class CodeExplorerAndIntelTests(unittest.TestCase):
    def _make_sample(self, tmp: str) -> Path:
        repo = Path(tmp) / "ce_repo"
        _init_temp_repo(repo, with_commit=True, dirty=True)
        (repo / "src").mkdir()
        (repo / "src" / "hello.py").write_text("def greet():\n    return 'HelloWorldToken'\n", encoding="utf-8")
        (repo / ".env").write_text("SECRET=NEVER_EXPOSE", encoding="utf-8")
        (repo / "big.txt").write_bytes(b"A" * (600 * 1024))
        (repo / "bin.dat").write_bytes(b"abc\x00def")
        return repo

    def test_explorer_tree_and_sensitive_exclusion(self) -> None:
        from backend.code_explorer import list_directory
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._make_sample(tmp)
            names = [e["name"] for e in list_directory(str(repo))["entries"]]
            self.assertIn("src", names)
            self.assertNotIn(".env", names)
            self.assertNotIn(".git", names)

    def test_explorer_path_traversal_and_sensitive_rejected(self) -> None:
        from backend.code_explorer import read_source_file
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._make_sample(tmp)
            with self.assertRaises(SecurityError):
                read_source_file(str(repo), "../outside.txt")
            with self.assertRaises(SecurityError):
                read_source_file(str(repo), ".env")
            with self.assertRaises(SecurityError):
                read_source_file(str(repo), "C:\\Windows\\System32\\cmd.exe")

    def test_explorer_oversized_and_binary_handling(self) -> None:
        from backend.code_explorer import read_source_file
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._make_sample(tmp)
            with self.assertRaises(SecurityError):
                read_source_file(str(repo), "big.txt")
            bin_res = read_source_file(str(repo), "bin.dat")
            self.assertTrue(bin_res["is_binary"])
            self.assertEqual(bin_res["content"], "")

    def test_explorer_search_and_cancellation(self) -> None:
        from backend.code_explorer import search_project_text
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._make_sample(tmp)
            res = search_project_text(str(repo), "HelloWorldToken", extensions=[".py"])
            self.assertEqual(len(res["matches"]), 1)
            self.assertEqual(res["matches"][0]["rel_path"], "src/hello.py")
            # Cancelled search stops safely
            ev = threading.Event()
            ev.set()
            res_c = search_project_text(str(repo), "HelloWorldToken", cancel_event=ev)
            self.assertTrue(res_c["truncated"])
            self.assertEqual(len(res_c["matches"]), 0)

    def test_explorer_git_diff_readonly(self) -> None:
        from backend.code_explorer import get_git_diff
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._make_sample(tmp)
            diff = get_git_diff(str(repo), staged=False)
            self.assertIn("Modified.", diff["diff"])
            self.assertGreaterEqual(diff["added"], 1)

    def test_project_intelligence_report(self) -> None:
        from backend.project_intel import build_project_intelligence
        with tempfile.TemporaryDirectory() as tmp:
            repo = self._make_sample(tmp)
            st = get_repo_status_uncached(str(repo))
            rep = build_project_intelligence({"id": 999, "name": "ce_repo", "path": str(repo), "description": ""}, st, [], [], force=True)
            self.assertTrue(rep["documentation"]["has_readme"])
            self.assertTrue(rep["repository"]["is_dirty"])
            self.assertGreater(rep["structure"]["approx_loc"], 0)
            self.assertTrue(any("Uncommitted" in r["message"] for r in rep["recommendations"]))


class StudioAndActivityTests(unittest.TestCase):
    def test_studio_drafts_and_all_12_templates(self) -> None:
        from backend.studio import DOC_TYPES, StudioRepository, generate_studio_document
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "st.db")
            studio = StudioRepository(db)
            self.assertEqual(len(DOC_TYPES), 12)
            for dt in DOC_TYPES:
                md = generate_studio_document(doc_type=dt["id"], project={"name": "Demo"}, profile={}, intel={})
                self.assertIn("Demo", md)
            dr = studio.create_draft({"doc_type": "case_study", "title": "My Case Study", "content_markdown": "# Case"})
            self.assertEqual(len(studio.list_drafts(query="Case Study")), 1)
            upd = studio.update_draft(dr["id"], {"title": "Renamed Case"})
            self.assertEqual(upd["title"], "Renamed Case")
            self.assertTrue(any(h["kind"] == "portfolio" for h in db.universal_search("Renamed Case")))
            self.assertIn("portfolio_drafts", db.export_data())
            self.assertTrue(studio.delete_draft(dr["id"]))

    def test_activity_aggregation_and_deduplication(self) -> None:
        from backend.activity import aggregate_activity
        from backend.ai_center import AICenterRepository
        from backend.db_v3 import V3Repository
        from backend.studio import StudioRepository
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "act.db")
            v3 = V3Repository(db)
            aic = AICenterRepository(db, v3)
            studio = StudioRepository(db)
            # Workflow creates linked handoff — aggregator MUST deduplicate them into 1 event
            aic.create_workflow({"agent_id": "antigravity", "objective": "Build Timeline", "prompt_markdown": "# P", "create_handoff": True, "create_agent_task": True})
            studio.create_draft({"doc_type": "github_readme", "title": "README Draft", "content_markdown": "# Hi"})
            res = aggregate_activity(db=db, v3=v3, ai_center=aic, studio=studio, git_map={}, days=30)
            self.assertEqual(res["summary"]["workflows"], 1)
            self.assertEqual(sum(1 for e in res["events"] if e["kind"] == "handoff"), 0)
            self.assertEqual(res["summary"]["drafts"], 1)


class InstanceAndDiagnosticsTests(unittest.TestCase):
    def test_stale_instance_recovery(self) -> None:
        from backend.instance import detect_existing_instance, read_instance_file, write_instance_file, clear_instance_file
        with tempfile.TemporaryDirectory() as tmp:
            inst_file = Path(tmp) / "devdesk.instance.json"
            write_instance_file(65431, path=inst_file)
            self.assertEqual(read_instance_file(inst_file)["port"], 65431)
            # No server running on 65431 — must recover safely & clear stale file
            self.assertIsNone(detect_existing_instance(inst_file))
            self.assertFalse(inst_file.exists())
            clear_instance_file(inst_file)

    def test_diagnostics_and_backup_verification(self) -> None:
        from backend.backup import create_sqlite_backup
        from backend.diagnostics import _redact_user_path, run_diagnostics, verify_backup_file
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "d.db"
            bkp_dir = Path(tmp) / "backups"
            Database(db_path)
            bkp = create_sqlite_backup(db_path, bkp_dir, label="diag")
            v = verify_backup_file(Path(bkp["path"]))
            self.assertTrue(v["ok"])
            rep = run_diagnostics(db_path=db_path, backup_dir=bkp_dir, port=4173, started_at=time.time(), db_schema_version=5)
            self.assertTrue(all(c["ok"] for c in rep["checks"]))
            self.assertIn("Diagnostic Report", rep["sanitized_report"])
            self.assertIn("<user>", _redact_user_path(r"C:\Users\SomeRealUser\Projects"))


class SecurityAuditV37Tests(unittest.TestCase):
    def test_unc_device_and_ads_paths_rejected(self) -> None:
        from backend.code_explorer import read_source_file
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            _init_temp_repo(repo)
            for bad in (r"\\server\share\file.txt", r"\\.\pipe\test", "README.md:secretstream", "C:/Windows/win.ini"):
                with self.assertRaises(SecurityError, msg=f"Should reject: {bad}"):
                    read_source_file(str(repo), bad)

    def test_git_diff_filters_sensitive_files(self) -> None:
        from backend.code_explorer import _filter_sensitive_diff
        raw = (
            "diff --git a/README.md b/README.md\n+safe line\n"
            "diff --git a/.env b/.env\n+API_KEY=SUPERSECRET123\n"
            "diff --git a/secrets.key b/secrets.key\n+PRIVATE\n"
        )
        filtered, redacted = _filter_sensitive_diff(raw)
        self.assertEqual(redacted, 2)
        self.assertIn("safe line", filtered)
        self.assertNotIn("SUPERSECRET123", filtered)
        self.assertNotIn("PRIVATE", filtered)

    def test_backup_roundtrip_and_integrity(self) -> None:
        from backend.backup import create_sqlite_backup
        from backend.diagnostics import verify_backup_file
        from backend.ai_center import AICenterRepository
        from backend.db_v3 import V3Repository
        from backend.studio import StudioRepository
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "live.db"
            bkp_dir = Path(tmp) / "backups"
            db = Database(db_path)
            v3 = V3Repository(db)
            aic = AICenterRepository(db, v3)
            studio = StudioRepository(db)
            aic.create_workflow({"agent_id": "antigravity", "objective": "Audit test", "prompt_markdown": "# P"})
            studio.create_draft({"doc_type": "github_readme", "title": "Draft 1", "content_markdown": "# D"})
            bkp = create_sqlite_backup(db_path, bkp_dir, label="rt")
            self.assertTrue(verify_backup_file(Path(bkp["path"]))["ok"])
            # Mutate live db, then restore from backup and verify original records exist
            db_bkp = Database(bkp["path"])
            self.assertEqual(len(AICenterRepository(db_bkp, V3Repository(db_bkp)).list_workflows()), 1)
            self.assertEqual(len(StudioRepository(db_bkp).list_drafts()), 1)
            self.assertEqual(db_bkp.schema_version(), 5)

    def test_malformed_api_input_returns_clean_400(self) -> None:
        server = create_server("127.0.0.1", 0, db_path=Path(tempfile.mkdtemp()) / "api.db")
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/api/explorer/search"
            req = urllib.request.Request(
                url,
                data=b'{"project_id": "not-an-int", "query": "abc"}',
                headers={"Content-Type": "application/json", "X-DevDesk-CSRF": server.csrf_token},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(ctx.exception.code, 400)
        finally:
            server.jobs.shutdown()
            server.shutdown()
            server.server_close()


class ReleaseBlockerV38Tests(unittest.TestCase):
    def test_concurrent_single_instance_mutex_windows(self) -> None:
        import subprocess
        import sys
        from backend.instance import SingleInstanceLock

        with tempfile.TemporaryDirectory() as tmp:
            unicode_dir = Path(tmp) / "DevDesk Tést Dir"
            unicode_dir.mkdir(parents=True, exist_ok=True)
            lock = SingleInstanceLock(unicode_dir)
            self.assertTrue(lock.acquire())
            try:
                # Spawn a real second process competing for the same OS lock
                code = (
                    f"import sys; sys.path.insert(0, {str(Path(__file__).resolve().parent.parent)!r}); "
                    f"from pathlib import Path; from backend.instance import SingleInstanceLock; "
                    f"lk = SingleInstanceLock(Path({str(unicode_dir)!r})); "
                    f"sys.exit(0 if lk.acquire() else 42)"
                )
                proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=10)
                self.assertEqual(proc.returncode, 42, f"Expected lock contention exit 42, got {proc.returncode}: {proc.stderr}")
            finally:
                lock.release()
            # After release, another process can acquire cleanly
            proc2 = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=10)
            self.assertEqual(proc2.returncode, 0, f"Expected clean re-acquire exit 0, got {proc2.returncode}: {proc2.stderr}")

    def test_nonce_ownership_rejects_generic_health(self) -> None:
        from backend.instance import detect_existing_instance, hash_data_dir, verify_devdesk_health, write_instance_file

        with tempfile.TemporaryDirectory() as tmp:
            dd = Path(tmp)
            inst_file = dd / "devdesk.instance.json"
            server = create_server("127.0.0.1", 0, db_path=dd / "t.db")
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                port = server.server_port
                # Mismatched nonce must be rejected even though app == DevDesk
                self.assertIsNone(verify_devdesk_health(port, expected_nonce="0" * 32))
                # Mismatched data_dir_hash must be rejected
                self.assertIsNone(verify_devdesk_health(port, expected_data_dir_hash="f" * 24))
                # Valid nonce + hash must succeed
                self.assertIsNotNone(
                    verify_devdesk_health(
                        port,
                        expected_nonce=server.instance_nonce,
                        expected_data_dir_hash=server.data_dir_hash,
                    )
                )
                # Legacy metadata without nonce must be rejected and cleared
                inst_file.write_text(json.dumps({"app": "DevDesk", "port": port}), encoding="utf-8")
                self.assertIsNone(detect_existing_instance(inst_file, expected_data_dir_hash=hash_data_dir(dd)))
                self.assertFalse(inst_file.exists())
                # Valid nonce metadata must be accepted
                write_instance_file(port, inst_file, instance_nonce=server.instance_nonce, data_dir_hash=server.data_dir_hash)
                found = detect_existing_instance(inst_file, expected_data_dir_hash=server.data_dir_hash)
                self.assertIsNotNone(found)
                self.assertEqual(found["port"], port)
            finally:
                server.jobs.shutdown()
                server.shutdown()
                server.server_close()

    def test_git_diff_blocks_renamed_and_quoted_sensitive_files(self) -> None:
        from backend.code_explorer import _filter_sensitive_diff

        sample = (
            "diff --git a/.env b/safe.txt\n"
            "similarity index 100%\n"
            "rename from .env\n"
            "rename to safe.txt\n"
            "--- a/.env\n"
            "+++ b/safe.txt\n"
            "@@ -1 +1 @@\n"
            "-SECRET=abc\n"
            "+SECRET=xyz\n"
            'diff --git "a/dir with spaces/.env" "b/dir with spaces/.env"\n'
            "--- \"a/dir with spaces/.env\"\n"
            "+++ \"b/dir with spaces/.env\"\n"
            "@@ -1 +1 @@\n"
            "-TOKEN=123\n"
            "+TOKEN=456\n"
            "diff --git a/node_modules/pkg/index.js b/node_modules/pkg/index.js\n"
            "--- a/node_modules/pkg/index.js\n"
            "+++ b/node_modules/pkg/index.js\n"
            "@@ -1 +1 @@\n"
            "-x\n"
            "+y\n"
            "diff --git a/app.py b/app.py\n"
            "--- a/app.py\n"
            "+++ b/app.py\n"
            "@@ -1 +1 @@\n"
            "-print(1)\n"
            "+print(2)\n"
        )
        filtered, redacted = _filter_sensitive_diff(sample)
        self.assertEqual(redacted, 3)
        self.assertNotIn("SECRET=", filtered)
        self.assertNotIn("TOKEN=", filtered)
        self.assertNotIn("node_modules", filtered)
        self.assertIn("print(2)", filtered)

    def test_http_request_timeout_and_bad_content_length(self) -> None:
        import http.client
        from backend.server import DevDeskHandler

        self.assertGreater(DevDeskHandler.timeout, 0)
        server = create_server("127.0.0.1", 0, db_path=Path(tempfile.mkdtemp()) / "api.db")
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            conn.request(
                "POST",
                "/api/projects/manual",
                body=b"",
                headers={"X-DevDesk-CSRF": server.csrf_token, "Content-Length": "abc"},
            )
            resp = conn.getresponse()
            self.assertEqual(resp.status, 400)
            payload = json.loads(resp.read().decode("utf-8"))
            self.assertIn("error", payload)
            conn.close()
        finally:
            server.jobs.shutdown()
            server.shutdown()
            server.server_close()


class ReleasePrepV39Tests(unittest.TestCase):
    def test_backup_retention_protects_milestone_backups(self) -> None:
        import os
        from backend.backup import classify_backup, list_backups, prune_backups

        with tempfile.TemporaryDirectory() as tmp:
            bdir = Path(tmp) / "backups"
            bdir.mkdir()
            protected_names = [
                "devdesk-pre-v2-backup.db",
                "devdesk-pre-v3-backup.db",
                "devdesk-pre-v38-20261219T214654Z.db",
                "devdesk-milestone-release.db",
                "devdesk-protected-snapshot.db",
            ]
            for idx, name in enumerate(protected_names):
                p = bdir / name
                p.write_bytes(b"sqlite")
                os.utime(p, (1000 + idx, 1000 + idx))
                self.assertEqual(classify_backup(name), "milestone")

            # Create 5 rolling backups newer than the protected milestone files
            for idx in range(5):
                p = bdir / f"devdesk-manual-20261220T00000{idx}Z.db"
                p.write_bytes(b"sqlite")
                os.utime(p, (2000 + idx, 2000 + idx))
                self.assertEqual(classify_backup(p.name), "rolling")

            removed = prune_backups(bdir, retention=2)
            self.assertEqual(removed, 3)

            remaining = {item["filename"]: item for item in list_backups(bdir)}
            # All 5 protected milestone backups must remain intact
            for name in protected_names:
                self.assertIn(name, remaining)
                self.assertTrue(remaining[name]["protected"])
                self.assertEqual(remaining[name]["backup_type"], "milestone")
            # Only the 2 newest rolling backups remain
            rolling = [k for k, v in remaining.items() if v["backup_type"] == "rolling"]
            self.assertEqual(len(rolling), 2)

    def test_git_diff_closes_pipes_without_resource_warnings(self) -> None:
        import subprocess
        import warnings
        from backend.code_explorer import get_git_diff

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            subprocess.run(["git", "init"], cwd=str(repo), check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(repo), check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=str(repo), check=True, capture_output=True)
            f = repo / "app.py"
            f.write_text("print('v1')\n", encoding="utf-8")
            subprocess.run(["git", "add", "app.py"], cwd=str(repo), check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=str(repo), check=True, capture_output=True)
            f.write_text("print('v2')\n", encoding="utf-8")

            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always", ResourceWarning)
                for _ in range(3):
                    res = get_git_diff(str(repo), staged=False)
                    self.assertIn("print('v2')", res["diff"])
            res_warnings = [w for w in caught if issubclass(w.category, ResourceWarning)]
            self.assertEqual(res_warnings, [], f"Unexpected ResourceWarnings: {res_warnings}")


class ReleaseV40Tests(unittest.TestCase):
    def test_sidebar_version_is_dynamic_and_not_hardcoded(self) -> None:
        html = (Path(__file__).resolve().parent.parent / "frontend" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="sidebarVersionPill"', html)
        self.assertNotIn(">3.2<", html)
        app_js = (Path(__file__).resolve().parent.parent / "frontend" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn("sidebarVersionPill", app_js)

    def test_syntax_highlighter_single_pass_no_html_corruption(self) -> None:
        import subprocess
        ui_js = Path(__file__).resolve().parent.parent / "frontend" / "js" / "ui.js"
        js_code = f"""
import {{ highlightCodeTokens }} from {ui_js.as_uri()!r};
const src = [
  'import {{ api }} from "./api.js"; // var comment',
  'const s = "hello var world";',
  'const x = "<script>alert(1)</script>";',
  'const n = 42;',
].join("\\n");
const out = highlightCodeTokens(src);
if (out.includes("style=\\"color:<span")) process.exit(2);
if (out.includes("<script>")) process.exit(3);
if (!out.includes("&lt;script&gt;alert(1)&lt;/script&gt;")) process.exit(4);
if (!out.includes("tok-keyword") || !out.includes("tok-string") || !out.includes("tok-comment")) process.exit(5);
console.log("HIGHLIGHT_OK");
"""
        # Use a temporary .mjs file because Node won't run ESM imports directly via -e without --input-type=module
        proc = subprocess.run(["node", "--input-type=module", "-e", js_code], capture_output=True, text=True, timeout=10)
        self.assertEqual(proc.returncode, 0, f"Highlighter test failed: {proc.stderr} {proc.stdout}")
        self.assertIn("HIGHLIGHT_OK", proc.stdout)

    def test_markdown_preview_compact_no_newline_double_spacing(self) -> None:
        import subprocess
        ui_js = Path(__file__).resolve().parent.parent / "frontend" / "js" / "ui.js"
        js_code = f"""
import {{ renderSafeMarkdown }} from {ui_js.as_uri()!r};
const md = "# Title\\n\\nParagraph one.\\n\\n- Item A\\n- Item B\\n\\n<img src=x onerror=alert(1)>";
const out = renderSafeMarkdown(md);
if (out.includes("\\n")) process.exit(2);
if (out.includes("<img")) process.exit(3);
if (!out.includes("<h2") || !out.includes("<p") || !out.includes("<ul") || !out.includes("<li")) process.exit(4);
console.log("MARKDOWN_OK");
"""
        proc = subprocess.run(["node", "--input-type=module", "-e", js_code], capture_output=True, text=True, timeout=10)
        self.assertEqual(proc.returncode, 0, f"Markdown test failed: {proc.stderr} {proc.stdout}")
        self.assertIn("MARKDOWN_OK", proc.stdout)

    def test_backfill_missing_stacks_populates_empty_languages_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "empty_proj"
            p1.mkdir()
            (p1 / "main.py").write_text("print(1)\n", encoding="utf-8")
            p2 = Path(tmp) / "manual_proj"
            p2.mkdir()
            (p2 / "app.py").write_text("print(2)\n", encoding="utf-8")

            db_path = Path(tmp) / "t.db"
            db = Database(db_path)
            db.create_or_update_discovered_project(name="EmptyProj", path=str(p1), languages=[], frameworks=[])
            db.create_or_update_discovered_project(name="ManualProj", path=str(p2), languages=["Rust"], frameworks=["Custom"])

            server = create_server("127.0.0.1", 0, db_path=db_path)
            try:
                projs = {p["name"]: p for p in server.db.list_projects()}
                self.assertIn("Python", projs["EmptyProj"]["languages"])
                self.assertEqual(projs["ManualProj"]["languages"], ["Rust"])
                self.assertEqual(projs["ManualProj"]["frameworks"], ["Custom"])
            finally:
                server.jobs.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
