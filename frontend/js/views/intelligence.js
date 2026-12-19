/**
 * Project Intelligence Center (DevDesk v3.4.0)
 * Transparent, read-only findings separated into 7 categories with
 * deterministic actionable recommendations and explicit refresh.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { navigate, state } from "../state.js";
import { escapeHtml, toast } from "../ui.js";

export async function renderIntelligence(root, initialProjectId) {
  if (!state.projects.length) {
    root.innerHTML = `<div class="page-header"><div><h1 class="page-title">Project Intelligence</h1></div></div><div class="empty-state"><div class="empty-title">No projects registered</div><div class="empty-desc">Discover or add a project to inspect its structure, docs, tooling, and readiness.</div></div>`;
    return;
  }

  let pid = Number(initialProjectId) || state.projects[0].id;
  if (!state.projects.some((p) => p.id === pid)) pid = state.projects[0].id;

  const draw = async (force = false) => {
    root.innerHTML = `<div class="page-header"><div><h1 class="page-title">Project Intelligence</h1><p class="page-subtitle">Inspecting project…</p></div></div>`;
    let r;
    try {
      r = await api.get(`/api/intelligence?project_id=${pid}${force ? "&refresh=1" : ""}`);
    } catch (err) {
      root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>${escapeHtml(err.message)}</span></div>`;
      return;
    }

    const st = r.structure || {};
    const doc = r.documentation || {};
    const tl = r.tooling || {};
    const ts = r.testing || {};
    const repo = r.repository || {};
    const mgmt = r.management || {};
    const recs = r.recommendations || [];

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Project Intelligence</h1>
          <p class="page-subtitle">Read-only inspection · ${new Date(r.inspected_at * 1000).toLocaleTimeString()}${st.truncated ? " · truncated at safety limit" : ""}</p>
        </div>
        <div class="page-actions">
          <select id="piProjSel" class="select" style="min-width:180px">${state.projects.map((p) => `<option value="${p.id}" ${p.id === pid ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}</select>
          <button class="btn btn-sm" type="button" id="piRefreshBtn">${icon("refresh", 13)}Refresh</button>
          <button class="btn btn-sm btn-primary" type="button" data-nav="/explorer/${pid}">${icon("terminal", 13)}Code Explorer</button>
        </div>
      </div>

      <section class="kpi-grid">
        <div class="kpi-card"><div class="kpi-top"><span>Files Inspected</span>${icon("fileText", 14)}</div><div class="kpi-value">${st.file_count || 0}${st.truncated ? "+" : ""}</div></div>
        <div class="kpi-card"><div class="kpi-top"><span>Approx. LOC</span>${icon("barChart", 14)}</div><div class="kpi-value">${Number(st.approx_loc || 0).toLocaleString()}</div></div>
        <div class="kpi-card"><div class="kpi-top"><span>Test Files Found</span>${icon("check", 14)}</div><div class="kpi-value">${ts.test_files_found || 0}</div></div>
        <div class="kpi-card"><div class="kpi-top"><span>Recommendations</span>${icon("alert", 14)}</div><div class="kpi-value" style="${recs.length ? "color:var(--warning)" : "color:var(--success)"}">${recs.length}</div></div>
      </section>

      <div class="bento-grid">
        <div class="card span-12">
          <div class="card-header"><h2 class="card-title">${icon("alert", 15)}Actionable Recommendations</h2></div>
          ${recs.length ? `<div class="list-stack">${recs.map((rec) => `
            <div class="list-row">
              <div class="list-row-main"><div class="list-row-title">${escapeHtml(rec.message)}</div><div class="list-row-sub">${escapeHtml(rec.category)}</div></div>
              <span class="badge ${rec.severity === "warning" ? "badge-warning" : ""}">${escapeHtml(rec.severity)}</span>
            </div>
          `).join("")}</div>` : `<div class="muted" style="color:var(--success)">${icon("check", 14)} All checked baseline criteria are present.</div>`}
        </div>

        <div class="card span-6">
          <div class="card-header"><h2 class="card-title">${icon("projects", 15)}Structure &amp; Languages</h2></div>
          <div class="list-stack">
            ${(st.lang_counts || []).map((lc) => `<div class="checklist-item"><span>${escapeHtml(lc.language)}</span><span class="mono muted">${lc.files} file(s)</span></div>`).join("") || `<div class="muted">No source files counted.</div>`}
          </div>
        </div>

        <div class="card span-6">
          <div class="card-header"><h2 class="card-title">${icon("fileText", 15)}Documentation &amp; Tooling</h2></div>
          <div class="list-stack">
            <div class="checklist-item"><span>README</span><span class="badge ${doc.has_readme ? "badge-success" : ""}">${doc.has_readme ? "Present" : "Missing"}</span></div>
            <div class="checklist-item"><span>LICENSE</span><span class="badge ${doc.has_license ? "badge-success" : ""}">${doc.has_license ? "Present" : "Missing"}</span></div>
            <div class="checklist-item"><span>AGENTS.md</span><span class="badge ${doc.has_agents_md ? "badge-success" : ""}">${doc.has_agents_md ? "Present" : "Missing"}</span></div>
            <div class="checklist-item"><span>Manifests</span><span class="mono">${escapeHtml((tl.manifests || []).join(", ") || "None")}</span></div>
            <div class="checklist-item"><span>Lockfiles</span><span class="mono">${escapeHtml((tl.lockfiles || []).join(", ") || "None")}</span></div>
          </div>
        </div>

        <div class="card span-6">
          <div class="card-header"><h2 class="card-title">${icon("git", 15)}Repository Readiness</h2></div>
          <div class="list-stack">
            <div class="checklist-item"><span>Git branch</span><span class="mono">${escapeHtml(repo.branch || "Not Git")}</span></div>
            <div class="checklist-item"><span>Working tree</span><span class="badge ${repo.is_dirty ? "badge-warning" : "badge-success"}">${repo.is_dirty ? `Dirty (+${repo.staged}S / ${repo.unstaged}U / ${repo.untracked}?)` : "Clean"}</span></div>
            <div class="checklist-item"><span>Local upstream</span><span class="mono">${repo.upstream ? `${escapeHtml(repo.upstream)} (+${repo.ahead}/-${repo.behind})` : "None"}</span></div>
          </div>
        </div>

        <div class="card span-6">
          <div class="card-header"><h2 class="card-title">${icon("tasks", 15)}Testing &amp; Management</h2></div>
          <div class="list-stack">
            <div class="checklist-item"><span>Test directory</span><span class="badge ${ts.has_test_dir ? "badge-success" : ""}">${ts.has_test_dir ? "Present" : "Missing"}</span></div>
            <div class="checklist-item"><span>Pending / Overdue tasks</span><span class="mono">${mgmt.pending_tasks} / ${mgmt.overdue_tasks}</span></div>
            <div class="checklist-item"><span>Milestones</span><span class="mono">${mgmt.milestones}</span></div>
          </div>
          <p class="field-hint" style="margin:8px 0 0">${escapeHtml(ts.note)}</p>
        </div>
      </div>
    `;

    root.querySelector("#piProjSel").addEventListener("change", (e) => { pid = Number(e.target.value); draw(false); });
    root.querySelector("#piRefreshBtn").addEventListener("click", () => { toast("Refreshing intelligence…", "info"); draw(true); });
    root.querySelectorAll("[data-nav]").forEach((el) => el.addEventListener("click", () => navigate(el.getAttribute("data-nav"))));
  };

  draw(false);
}
