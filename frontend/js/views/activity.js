/**
 * Unified Developer Activity Timeline (DevDesk v3.5.0)
 * Deduplicated chronological feed across Git, tasks, focus, AI workflows,
 * handoffs, journal, knowledge base & portfolio drafts.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { navigate, state } from "../state.js";
import { copyText, escapeHtml, formatRelativeTime } from "../ui.js";

const KIND_LABELS = {
  commit: "Commit",
  task: "Task Done",
  focus: "Focus",
  workflow: "AI Workflow",
  handoff: "Handoff",
  journal: "Journal",
  knowledge: "Knowledge",
  portfolio: "Draft",
};

export async function renderActivity(root) {
  let days = 30;
  let projectId = "";
  let eventType = "all";
  let query = "";

  const draw = async () => {
    const params = new URLSearchParams({ days: String(days), type: eventType });
    if (projectId) params.set("project_id", projectId);
    if (query) params.set("q", query);
    const data = await api.get(`/api/activity?${params.toString()}`);
    const events = data.events || [];
    const hm = data.heatmap || [];
    const sum = data.summary || {};
    const maxHm = Math.max(...hm.map((h) => h.count), 1);

    const summaryMd = `# DevDesk Activity Review (Last ${days}d)\n- Active days: ${sum.active_days || 0}\n- Local commits: ${sum.commits || 0}\n- Completed tasks: ${sum.tasks_completed || 0}\n- Focus sessions: ${sum.focus_sessions || 0}\n- AI workflows: ${sum.workflows || 0}\n- Journal entries: ${sum.journal_entries || 0}\n- Portfolio drafts: ${sum.drafts || 0}`;

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Activity Timeline</h1>
          <p class="page-subtitle">Unified local activity across Git, tasks, focus, AI workflows, journal &amp; drafts</p>
        </div>
        <div class="page-actions">
          <button class="btn btn-sm" type="button" id="actCopySumBtn">${icon("copy", 12)}Copy Review</button>
        </div>
      </div>

      <section class="kpi-grid">
        <div class="kpi-card"><div class="kpi-top"><span>Total Events</span>${icon("clock", 14)}</div><div class="kpi-value">${sum.total_events || 0}</div></div>
        <div class="kpi-card"><div class="kpi-top"><span>Active Days</span>${icon("flag", 14)}</div><div class="kpi-value">${sum.active_days || 0}</div></div>
        <div class="kpi-card"><div class="kpi-top"><span>Commits</span>${icon("commit", 14)}</div><div class="kpi-value">${sum.commits || 0}</div></div>
        <div class="kpi-card"><div class="kpi-top"><span>Tasks / Workflows</span>${icon("check", 14)}</div><div class="kpi-value">${(sum.tasks_completed || 0)} / ${(sum.workflows || 0)}</div></div>
      </section>

      ${hm.some((h) => h.count > 0) ? `
        <div class="card" style="margin-bottom:14px">
          <div class="card-header" style="margin-bottom:8px"><h2 class="card-title">${icon("barChart", 15)}Activity Heatmap (${hm.length}d)</h2></div>
          <div class="heatmap-grid" style="grid-template-columns:repeat(${Math.min(hm.length, 30)},minmax(0,1fr))">
            ${hm.slice(-30).map((h) => {
              const lv = h.count === 0 ? "" : h.count / maxHm > 0.7 ? "lv4" : h.count / maxHm > 0.4 ? "lv3" : h.count / maxHm > 0.15 ? "lv2" : "lv1";
              return `<div class="hm-cell ${lv}" title="${escapeHtml(h.date)}: ${h.count} event(s)"></div>`;
            }).join("")}
          </div>
        </div>
      ` : ""}

      <div class="toolbar">
        <div class="toolbar-group">
          <select id="actDays" class="select" style="width:125px">
            <option value="1" ${days === 1 ? "selected" : ""}>Today</option>
            <option value="7" ${days === 7 ? "selected" : ""}>Last 7d</option>
            <option value="30" ${days === 30 ? "selected" : ""}>Last 30d</option>
            <option value="90" ${days === 90 ? "selected" : ""}>Last 90d</option>
          </select>
          <select id="actType" class="select" style="width:140px">
            <option value="all">All types</option>
            ${Object.entries(KIND_LABELS).map(([k, lbl]) => `<option value="${k}" ${eventType === k ? "selected" : ""}>${lbl}</option>`).join("")}
          </select>
          <select id="actProj" class="select" style="width:160px">
            <option value="">All projects</option>
            ${state.projects.map((p) => `<option value="${p.id}" ${projectId === String(p.id) ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}
          </select>
          <div class="search-wrap" style="width:210px">${icon("search", 14)}<input id="actQ" class="input" type="search" placeholder="Search events…" value="${escapeHtml(query)}" /></div>
        </div>
      </div>

      ${events.length ? `
        <div class="card">
          <div class="timeline">
            ${events.map((e) => `
              <div class="timeline-item" style="cursor:pointer" data-nav="${escapeHtml(e.href.replace(/^#/, ""))}">
                <span class="timeline-node"></span>
                <div style="min-width:0">
                  <div style="font-weight:500;font-size:13px">${escapeHtml(e.title)}</div>
                  <div class="muted" style="font-size:11px;display:flex;gap:6px;flex-wrap:wrap;margin-top:2px">
                    <span class="badge">${escapeHtml(KIND_LABELS[e.kind] || e.kind)}</span>
                    ${e.project_name ? `<span>${escapeHtml(e.project_name)}</span>` : ""}
                    ${e.sub ? `<span>· ${escapeHtml(e.sub)}</span>` : ""}
                  </div>
                </div>
                <span class="muted" style="font-size:11px;white-space:nowrap">${escapeHtml(formatRelativeTime(e.timestamp))}</span>
              </div>
            `).join("")}
          </div>
        </div>
      ` : `<div class="empty-state"><div class="empty-title">No recorded events in this range</div></div>`}
    `;

    root.querySelector("#actCopySumBtn").addEventListener("click", () => copyText(summaryMd, "Review summary copied"));
    root.querySelector("#actDays").addEventListener("change", (e) => { days = Number(e.target.value); draw(); });
    root.querySelector("#actType").addEventListener("change", (e) => { eventType = e.target.value; draw(); });
    root.querySelector("#actProj").addEventListener("change", (e) => { projectId = e.target.value; draw(); });
    root.querySelector("#actQ").addEventListener("input", (e) => { query = e.target.value; draw(); });
    root.querySelectorAll("[data-nav]").forEach((el) => el.addEventListener("click", () => navigate(el.getAttribute("data-nav"))));
  };

  draw();
}
