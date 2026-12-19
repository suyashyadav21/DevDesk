/**
 * Developer Storage Intelligence — read-only artifact scanner.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { copyText, escapeHtml, formatBytes, formatRelativeTime, toast } from "../ui.js";

export async function renderStorage(root) {
  let activeJobId = null;

  const draw = async () => {
    let data;
    try {
      data = await api.get("/api/storage");
    } catch (err) {
      root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>${escapeHtml(err.message)}</span></div>`;
      return;
    }

    const items = data.items || [];
    const byCat = data.by_category || [];
    const byProj = data.by_project || [];

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Storage Intelligence</h1>
          <p class="page-subtitle">Read-only scan of development artifacts inside registered project directories</p>
        </div>
        <div class="page-actions">
          <button class="btn btn-primary" type="button" id="storScanBtn">${icon("search", 14)}Scan Registered Projects</button>
        </div>
      </div>

      <div class="notice" style="margin-bottom:14px">
        ${icon("info", 15)}
        <span>${escapeHtml(data.note)} Symlinks, junctions, and reparse points are never followed, and nested artifacts are never double-counted.</span>
      </div>

      <div id="storJobBox" style="display:none;margin-bottom:14px" class="card"></div>

      <section class="kpi-grid">
        <div class="kpi-card"><div class="kpi-top"><span>Total Artifact Size</span>${icon("hardDrive", 15)}</div><div class="kpi-value">${formatBytes(data.total_bytes)}</div></div>
        <div class="kpi-card"><div class="kpi-top"><span>Artifact Directories</span>${icon("projects", 15)}</div><div class="kpi-value">${items.length}</div></div>
        <div class="kpi-card"><div class="kpi-top"><span>Categories Found</span>${icon("grid", 15)}</div><div class="kpi-value">${byCat.length}</div></div>
        <div class="kpi-card"><div class="kpi-top"><span>Last Scan</span>${icon("clock", 15)}</div><div class="kpi-value" style="font-size:16px">${data.last_scanned_at ? escapeHtml(formatRelativeTime(data.last_scanned_at)) : "Never"}</div></div>
      </section>

      <div class="bento-grid">
        <div class="card span-6">
          <div class="card-header"><h2 class="card-title">${icon("projects", 15)}By Project</h2></div>
          ${byProj.length ? `
            <div class="list-stack">
              ${byProj.map((p) => {
                const pct = Math.max(3, Math.round((p.bytes / (data.total_bytes || 1)) * 100));
                return `<div class="bar-row"><span class="truncate">${escapeHtml(p.project)}</span><div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div><span class="mono muted" style="text-align:right;font-size:11px">${formatBytes(p.bytes)}</span></div>`;
              }).join("")}
            </div>
          ` : `<div class="muted">Run a scan to analyze storage.</div>`}
        </div>

        <div class="card span-6">
          <div class="card-header"><h2 class="card-title">${icon("hardDrive", 15)}By Artifact Category</h2></div>
          ${byCat.length ? `
            <div class="list-stack">
              ${byCat.map((c) => {
                const pct = Math.max(3, Math.round((c.bytes / (data.total_bytes || 1)) * 100));
                return `<div class="bar-row"><span class="truncate">${escapeHtml(c.category)}</span><div class="progress-track"><div class="progress-fill warning" style="width:${pct}%"></div></div><span class="mono muted" style="text-align:right;font-size:11px">${formatBytes(c.bytes)}</span></div>`;
              }).join("")}
            </div>
          ` : `<div class="muted">No artifact categories recorded yet.</div>`}
        </div>

        <div class="card span-12">
          <div class="card-header"><h2 class="card-title">${icon("list", 15)}Largest Artifact Directories</h2></div>
          ${items.length ? `
            <div style="overflow-x:auto">
              <table class="projects-table" style="border:none">
                <thead><tr><th>Directory</th><th>Project</th><th>Category</th><th>Size</th><th>Modified</th><th style="text-align:right">Actions</th></tr></thead>
                <tbody>
                  ${items.slice(0, 60).map((it) => `
                    <tr>
                      <td class="mono" style="font-size:11.5px;max-width:300px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${escapeHtml(it.artifact_path)}">${escapeHtml(it.artifact_name)}</td>
                      <td>${escapeHtml(it.project_name)}</td>
                      <td><span class="badge">${escapeHtml(it.category)}</span></td>
                      <td class="mono">${formatBytes(it.size_bytes)}</td>
                      <td class="muted" style="font-size:12px">${it.modified_at ? escapeHtml(formatRelativeTime(it.modified_at)) : "—"}</td>
                      <td style="text-align:right;white-space:nowrap">
                        <button class="btn btn-ghost btn-sm" type="button" data-open-p="${escapeHtml(it.artifact_path)}" title="Open in Explorer">${icon("folderOpen", 13)}</button>
                        <button class="btn btn-ghost btn-sm" type="button" data-copy-p="${escapeHtml(it.artifact_path)}" title="Copy path">${icon("copy", 13)}</button>
                      </td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          ` : `<div class="empty-state" style="padding:24px"><div class="empty-title">No scan results yet</div><div class="empty-desc">Click "Scan Registered Projects" to analyze artifact folders safely.</div></div>`}
        </div>
      </div>
    `;

    root.querySelector("#storScanBtn").addEventListener("click", async () => {
      try {
        const res = await api.post("/api/storage/scan", {});
        activeJobId = res.job.id;
        pollJob();
      } catch (err) {
        toast(err.message, "error");
      }
    });

    root.querySelectorAll("[data-copy-p]").forEach((btn) => {
      btn.addEventListener("click", () => copyText(btn.getAttribute("data-copy-p"), "Path copied"));
    });
    root.querySelectorAll("[data-open-p]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await api.post("/api/storage/open", { path: btn.getAttribute("data-open-p") });
          toast("Opened in File Explorer", "success");
        } catch (err) { toast(err.message, "error"); }
      });
    });
  };

  const pollJob = async () => {
    const box = root.querySelector("#storJobBox");
    if (!activeJobId || !box) return;
    try {
      const res = await api.get(`/api/jobs/${activeJobId}`);
      const job = res.job;
      box.style.display = "block";
      box.innerHTML = `
        <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:8px">
          <span><strong>${escapeHtml(job.label)}</strong> · ${escapeHtml(job.message || job.status)}</span>
          ${job.status === "running" || job.status === "queued" ? `<button class="btn btn-sm btn-danger" type="button" id="storCancelBtn">Cancel</button>` : ""}
        </div>
        <div class="progress-track"><div class="progress-fill" style="width:${Math.round((job.progress || 0) * 100)}%"></div></div>
      `;
      box.querySelector("#storCancelBtn")?.addEventListener("click", async () => {
        await api.post(`/api/jobs/${activeJobId}/cancel`, {});
      });
      if (job.status === "queued" || job.status === "running") {
        window.setTimeout(pollJob, 450);
      } else {
        activeJobId = null;
        if (job.status === "completed") toast("Storage scan complete", "success");
        else if (job.status === "cancelled") toast("Scan cancelled", "info");
        else toast(job.error || "Scan failed", "error");
        draw();
      }
    } catch {
      activeJobId = null;
    }
  };

  draw();
}
