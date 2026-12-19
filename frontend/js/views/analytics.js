/**
 * Developer Analytics & Reporting — strictly derived from real local data.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { escapeHtml, formatCompactDuration } from "../ui.js";

export async function renderAnalytics(root) {
  let d;
  try {
    d = await api.get("/api/analytics");
  } catch (err) {
    root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>${escapeHtml(err.message)}</span></div>`;
    return;
  }

  const maxStatus = Math.max(...(d.by_status || []).map((x) => x.count), 1);
  const maxLang = Math.max(...(d.by_language || []).map((x) => x.count), 1);
  const maxCommit = Math.max(...(d.commit_trend || []).map((x) => x.count), 1);

  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Analytics</h1>
        <p class="page-subtitle">Workspace reporting from real local Git, task, milestone, and focus records</p>
      </div>
    </div>

    <div class="notice" style="margin-bottom:14px">${icon("info", 15)}<span>${escapeHtml(d.disclaimer)}</span></div>

    <section class="kpi-grid">
      <div class="kpi-card"><div class="kpi-top"><span>Total Projects</span>${icon("projects", 15)}</div><div class="kpi-value">${d.projects_total}</div></div>
      <div class="kpi-card"><div class="kpi-top"><span>Repos Needing Attention</span>${icon("alert", 15)}</div><div class="kpi-value">${d.attention_count}</div></div>
      <div class="kpi-card"><div class="kpi-top"><span>Tasks Completed</span>${icon("check", 15)}</div><div class="kpi-value">${d.tasks_summary.completed} / ${d.tasks_summary.total}</div></div>
      <div class="kpi-card"><div class="kpi-top"><span>Focus (7 Days)</span>${icon("clock", 15)}</div><div class="kpi-value">${formatCompactDuration(d.focus.week_sec)}</div></div>
    </section>

    <div class="bento-grid">
      <div class="card span-6">
        <div class="card-header"><h2 class="card-title">${icon("projects", 15)}Projects by Status</h2></div>
        ${d.by_status.length ? `<div class="list-stack">${d.by_status.map((s) => `<div class="bar-row"><span style="text-transform:capitalize">${escapeHtml(s.label.replace("_", " "))}</span><div class="progress-track"><div class="progress-fill" style="width:${Math.max(4, Math.round((s.count / maxStatus) * 100))}%"></div></div><span class="mono muted" style="text-align:right">${s.count}</span></div>`).join("")}</div>` : `<div class="muted">No data yet.</div>`}
      </div>

      <div class="card span-6">
        <div class="card-header"><h2 class="card-title">${icon("barChart", 15)}Projects by Language</h2></div>
        ${d.by_language.length ? `<div class="list-stack">${d.by_language.map((l) => `<div class="bar-row"><span>${escapeHtml(l.label)}</span><div class="progress-track"><div class="progress-fill success" style="width:${Math.max(4, Math.round((l.count / maxLang) * 100))}%"></div></div><span class="mono muted" style="text-align:right">${l.count}</span></div>`).join("")}</div>` : `<div class="muted">No languages detected yet.</div>`}
      </div>

      <div class="card span-12">
        <div class="card-header"><h2 class="card-title">${icon("commit", 15)}30-Day Local Commit Trend</h2></div>
        ${d.commit_trend.some((b) => b.count > 0) ? `
          <div style="display:grid;grid-template-columns:repeat(30,minmax(0,1fr));align-items:end;gap:4px;height:96px;padding-top:10px">
            ${d.commit_trend.map((b) => {
              const pct = b.count > 0 ? Math.max(12, Math.round((b.count / maxCommit) * 100)) : 5;
              return `<div title="${escapeHtml(b.date)}: ${b.count} commit(s)" style="height:${pct}%;border-radius:3px 3px 1px 1px;background:${b.count > 0 ? "var(--accent)" : "var(--elevated)"}"></div>`;
            }).join("")}
          </div>
        ` : `<div class="muted">No commits recorded in the last 30 days across tracked repositories.</div>`}
      </div>

      <div class="card span-12">
        <div class="card-header"><h2 class="card-title">${icon("flag", 15)}Milestone Progress</h2></div>
        ${d.milestones.length ? `
          <div class="list-stack">
            ${d.milestones.map((m) => `
              <div class="bar-row" style="grid-template-columns:220px minmax(0,1fr) 70px">
                <span class="truncate"><strong>${escapeHtml(m.title)}</strong> <span class="muted">· ${escapeHtml(m.project_name)}</span></span>
                <div class="progress-track"><div class="progress-fill ${m.progress_pct === 100 ? "success" : ""}" style="width:${m.progress_pct}%"></div></div>
                <span class="mono muted" style="text-align:right">${m.progress_pct}%</span>
              </div>
            `).join("")}
          </div>
        ` : `<div class="muted">No milestones created yet. Add milestones inside any project detail view.</div>`}
      </div>
    </div>
  `;
}
