/**
 * Git Intelligence view (v2.0): heatmap, local branches, inactivity, timeline.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { navigate } from "../state.js";
import { copyText, escapeHtml, formatRelativeTime } from "../ui.js";

export async function renderGitActivity(root) {
  let statusFilter = "all";

  const draw = async (forceRefresh = false) => {
    let data;
    try {
      data = await api.get(`/api/git-activity${forceRefresh ? "?refresh=1" : ""}`);
    } catch (err) {
      root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>${escapeHtml(err.message)}</span></div>`;
      return;
    }

    const repos = (data.repositories || []).filter((r) => {
      if (statusFilter === "attention") return r.git?.needs_attention;
      if (statusFilter === "clean") return r.git?.is_git && !r.git?.needs_attention;
      return true;
    });
    const timeline = data.timeline || [];
    const heatmap = data.heatmap || [];
    const maxHm = Math.max(...heatmap.map((h) => h.count), 1);

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Git Intelligence</h1>
          <p class="page-subtitle">Read-only health indicators, 90-day local activity heatmap, branches &amp; timeline</p>
        </div>
        <div class="page-actions">
          <select id="gitFilter" class="select" style="width:140px">
            <option value="all" ${statusFilter === "all" ? "selected" : ""}>All repos</option>
            <option value="attention" ${statusFilter === "attention" ? "selected" : ""}>Needs attention</option>
            <option value="clean" ${statusFilter === "clean" ? "selected" : ""}>Clean</option>
          </select>
          <button class="btn" type="button" id="gitRefreshBtn">${icon("refresh", 14)}Refresh</button>
        </div>
      </div>

      <div class="notice" style="margin-bottom:14px">${icon("info", 15)}<span>${escapeHtml(data.note)}</span></div>

      <div class="bento-grid">
        ${heatmap.some((h) => h.count > 0) ? `
          <div class="card span-12">
            <div class="card-header">
              <h2 class="card-title">${icon("commit", 15)}90-Day Local Commit Heatmap</h2>
              <span class="badge">${heatmap.reduce((a, b) => a + b.count, 0)} local commit(s)</span>
            </div>
            <div class="heatmap-grid">
              ${heatmap.map((h) => {
                const lv = h.count === 0 ? "" : h.count / maxHm > 0.75 ? "lv4" : h.count / maxHm > 0.45 ? "lv3" : h.count / maxHm > 0.2 ? "lv2" : "lv1";
                return `<div class="hm-cell ${lv}" title="${escapeHtml(h.date)}: ${h.count} commit(s)"></div>`;
              }).join("")}
            </div>
          </div>
        ` : ""}

        <div class="card span-12">
          <div class="card-header"><h2 class="card-title">${icon("branch", 15)}Repository Health (${repos.length})</h2></div>
          ${repos.length ? `
            <div style="overflow-x:auto">
              <table class="projects-table" style="border:none">
                <thead><tr><th>Repository</th><th>Branch / Local</th><th>Tracking (Local Ref)</th><th>Status</th><th>Inactive</th><th>Remote</th></tr></thead>
                <tbody>
                  ${repos.map((r) => {
                    const g = r.git || {};
                    const st = !r.exists
                      ? `<span class="badge badge-error">Missing</span>`
                      : !g.is_git
                        ? `<span class="badge">Not Git</span>`
                        : g.needs_attention
                          ? `<span class="badge badge-warning">${escapeHtml((g.attention_reasons || []).join(" · "))}</span>`
                          : `<span class="badge badge-success">Clean</span>`;
                    return `
                      <tr data-pid="${r.id}">
                        <td><strong>${escapeHtml(r.name)}</strong></td>
                        <td>
                          <span class="mono" style="font-size:12px">${g.is_git ? escapeHtml(g.branch || "HEAD") : "—"}</span>
                          ${g.local_branches?.length > 1 ? `<span class="badge" style="margin-left:4px">+${g.local_branches.length - 1}</span>` : ""}
                        </td>
                        <td class="mono" style="font-size:12px">${g.upstream ? `+${g.ahead || 0} / -${g.behind || 0}` : `<span class="muted">No upstream</span>`}</td>
                        <td>${st}</td>
                        <td class="muted" style="font-size:12px">${g.inactivity_days !== null && g.inactivity_days !== undefined ? `${g.inactivity_days}d` : "—"}</td>
                        <td>${g.remote_url ? `<button class="btn btn-ghost btn-sm mono" type="button" data-copy="${escapeHtml(g.remote_url)}" style="max-width:200px;overflow:hidden;text-overflow:ellipsis">${escapeHtml(g.remote_url)}</button>` : `<span class="muted">—</span>`}</td>
                      </tr>
                    `;
                  }).join("")}
                </tbody>
              </table>
            </div>
          ` : `<div class="muted">No matching repositories.</div>`}
        </div>

        <div class="card span-12">
          <div class="card-header"><h2 class="card-title">${icon("commit", 15)}Cross-Project Commit Timeline</h2></div>
          ${timeline.length ? `
            <div class="timeline">
              ${timeline.map((c) => `
                <div class="timeline-item" style="cursor:pointer" data-pid="${c.project_id}">
                  <span class="timeline-node"></span>
                  <div style="min-width:0">
                    <div style="font-weight:500">${escapeHtml(c.subject)}</div>
                    <div class="muted" style="font-size:11px;margin-top:2px;display:flex;gap:8px;flex-wrap:wrap">
                      <span class="badge">${escapeHtml(c.project_name)}</span>
                      <span class="mono">${escapeHtml(c.short_hash)}</span>
                      <span>${escapeHtml(c.author)}</span>
                    </div>
                  </div>
                  <span class="muted" style="font-size:11px;white-space:nowrap">${escapeHtml(formatRelativeTime(c.date))}</span>
                </div>
              `).join("")}
            </div>
          ` : `<div class="muted">No commits recorded yet.</div>`}
        </div>
      </div>
    `;

    root.querySelector("#gitFilter").addEventListener("change", (e) => { statusFilter = e.target.value; draw(false); });
    root.querySelector("#gitRefreshBtn").addEventListener("click", () => draw(true));
    root.querySelectorAll("[data-copy]").forEach((btn) => btn.addEventListener("click", (e) => { e.stopPropagation(); copyText(btn.getAttribute("data-copy"), "Remote URL copied"); }));
    root.querySelectorAll("[data-pid]").forEach((el) => el.addEventListener("click", () => navigate(`/project/${el.getAttribute("data-pid")}`)));
  };

  draw(false);
}
