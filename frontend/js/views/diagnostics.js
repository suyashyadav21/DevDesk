/**
 * Application Diagnostics & Maintenance Center (DevDesk v3.6.0).
 */

import { api } from "../api.js";
import { clearAllRecoverySession } from "../drafts.js";
import { icon } from "../icons.js";
import { confirmDialog, copyText, escapeHtml, formatBytes, toast } from "../ui.js";

export async function renderDiagnostics(root) {
  const draw = async () => {
    let d;
    try { d = await api.get("/api/diagnostics"); }
    catch (err) { root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>${escapeHtml(err.message)}</span></div>`; return; }

    const info = d.info || {};
    const checks = d.checks || [];

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Diagnostics &amp; Maintenance</h1>
          <p class="page-subtitle">Local health checks, sanitized diagnostic report &amp; safe maintenance controls</p>
        </div>
        <div class="page-actions">
          <button class="btn btn-sm" type="button" id="diagRefreshBtn">${icon("refresh", 13)}Re-run Checks</button>
          <button class="btn btn-sm btn-primary" type="button" id="diagCopyRepBtn">${icon("copy", 13)}Copy Report</button>
        </div>
      </div>

      <section class="kpi-grid">
        <div class="kpi-card"><div class="kpi-top"><span>Version / Schema</span>${icon("sparkles", 14)}</div><div class="kpi-value" style="font-size:19px">v${escapeHtml(info.version)} <span class="muted" style="font-size:12px">s${info.schema_version}</span></div></div>
        <div class="kpi-card"><div class="kpi-top"><span>PID / Port</span>${icon("cpu", 14)}</div><div class="kpi-value" style="font-size:19px">${info.pid} <span class="muted" style="font-size:12px">:${info.port}</span></div></div>
        <div class="kpi-card"><div class="kpi-top"><span>DB Size / Backups</span>${icon("database", 14)}</div><div class="kpi-value" style="font-size:19px">${formatBytes(info.db_size_bytes)} <span class="muted" style="font-size:12px">/ ${info.backup_count}</span></div></div>
        <div class="kpi-card"><div class="kpi-top"><span>Backend RAM</span>${icon("hardDrive", 14)}</div><div class="kpi-value" style="font-size:19px">${info.backend_memory_bytes ? formatBytes(info.backend_memory_bytes) : "—"}</div></div>
      </section>

      <div class="bento-grid">
        <div class="card span-6">
          <div class="card-header"><h2 class="card-title">${icon("check", 15)}Integrity &amp; System Checks</h2></div>
          <div class="list-stack">
            ${checks.map((c) => `
              <div class="checklist-item">
                <div><strong>${escapeHtml(c.label)}</strong><div class="muted" style="font-size:11px">${escapeHtml(c.detail)}</div></div>
                <span class="badge ${c.ok ? "badge-success" : "badge-warning"}">${c.ok ? "PASS" : "WARN"}</span>
              </div>
            `).join("")}
          </div>
        </div>

        <div class="card span-6">
          <div class="card-header"><h2 class="card-title">${icon("settings", 15)}Maintenance Controls</h2></div>
          <div class="list-stack">
            <div class="list-row"><span>Create SQLite backup</span><button class="btn btn-sm btn-primary" type="button" id="dmBkpBtn">Backup Now</button></div>
            ${info.latest_backup ? `<div class="list-row"><span class="truncate" title="${escapeHtml(info.latest_backup)}">Verify latest backup</span><button class="btn btn-sm" type="button" id="dmVerifyBtn">Verify</button></div>` : ""}
            <div class="list-row"><span>Clear Git status cache</span><button class="btn btn-sm" type="button" id="dmClearCacheBtn">Clear Cache</button></div>
            <div class="list-row"><span>Open data directory</span><button class="btn btn-sm" type="button" id="dmOpenDataBtn">${icon("folderOpen", 12)}Open</button></div>
            <div class="list-row"><span>Clear local recovery drafts &amp; last route</span><button class="btn btn-sm btn-danger" type="button" id="dmClearSessBtn">Clear</button></div>
          </div>
          <div class="muted mono" style="font-size:11px;margin-top:10px">Python ${escapeHtml(info.python_version)} · ${escapeHtml(info.os)} · Uptime ${Math.round(info.uptime_sec || 0)}s</div>
        </div>

        <div class="card span-12">
          <div class="card-header"><h2 class="card-title">${icon("fileText", 15)}Sanitized Diagnostic Report</h2></div>
          <pre class="code-block" style="max-height:240px;overflow:auto">${escapeHtml(d.sanitized_report || "")}</pre>
        </div>
      </div>
    `;

    root.querySelector("#diagRefreshBtn").addEventListener("click", () => draw());
    root.querySelector("#diagCopyRepBtn").addEventListener("click", () => copyText(d.sanitized_report || "", "Sanitized report copied"));
    root.querySelector("#dmBkpBtn").addEventListener("click", async () => {
      const res = await api.post("/api/backups", {});
      toast(`Backup created: ${res.backup.filename}`, "success");
      draw();
    });
    root.querySelector("#dmVerifyBtn")?.addEventListener("click", async () => {
      const res = await api.post("/api/diagnostics/verify-backup", { filename: info.latest_backup });
      toast(res.ok ? `Backup OK: ${res.detail}` : `Backup WARN: ${res.detail}`, res.ok ? "success" : "error");
    });
    root.querySelector("#dmClearCacheBtn").addEventListener("click", async () => {
      await api.post("/api/diagnostics/clear-cache", {});
      toast("Git status cache cleared", "info");
    });
    root.querySelector("#dmOpenDataBtn").addEventListener("click", async () => {
      try { await api.post("/api/diagnostics/open-data", {}); toast("Opened data directory", "success"); }
      catch (err) { toast(err.message, "error"); }
    });
    root.querySelector("#dmClearSessBtn").addEventListener("click", async () => {
      if (!(await confirmDialog({ title: "Clear recovery drafts?", message: "This clears temporary localStorage recovery drafts and saved last route. Permanent SQLite records are untouched.", confirmLabel: "Clear", danger: true }))) return;
      clearAllRecoverySession();
      toast("Recovery session & drafts cleared", "info");
    });
  };

  draw();
}
