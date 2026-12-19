/**
 * Advanced Developer Analytics (DevDesk v3.5.0) — strictly real local data.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { escapeHtml, formatCompactDuration } from "../ui.js";

function barList(items, colorClass = "") {
  if (!items || !items.length) return `<div class="muted" style="font-size:12px">No records yet.</div>`;
  const max = Math.max(...items.map((x) => x.count), 1);
  return `<div class="list-stack">${items.map((it) => `
    <div class="bar-row">
      <span class="truncate" style="text-transform:capitalize">${escapeHtml(String(it.label).replace("_", " "))}</span>
      <div class="progress-track"><div class="progress-fill ${colorClass}" style="width:${Math.max(4, Math.round((it.count / max) * 100))}%"></div></div>
      <span class="mono muted" style="text-align:right">${it.count}</span>
    </div>
  `).join("")}</div>`;
}

export async function renderAnalytics(root) {
  let d;
  try { d = await api.get("/api/analytics"); }
  catch (err) { root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>${escapeHtml(err.message)}</span></div>`; return; }

  const ai = d.ai_summary || { workflows_total: 0, workflows_completed: 0, workflows_by_agent: [], agent_tasks_by_status: [] };
  const kb = d.knowledge_summary || { entries_total: 0, snippets_total: 0, journal_total: 0, drafts_total: 0, kb_by_category: [], snippets_by_language: [], drafts_by_type: [] };
  const maxCommit = Math.max(...(d.commit_trend || []).map((x) => x.count), 1);

  root.innerHTML = `
    <div class="page-header">
      <div><h1 class="page-title">Advanced Analytics</h1><p class="page-subtitle">Real local insights across projects, Git, tasks, focus, AI workflows &amp; career assets</p></div>
    </div>

    <div class="notice" style="margin-bottom:14px">${icon("info", 15)}<span>${escapeHtml(d.disclaimer)}</span></div>

    <section class="kpi-grid">
      <div class="kpi-card"><div class="kpi-top"><span>Projects / Attention</span>${icon("projects", 14)}</div><div class="kpi-value">${d.projects_total} <span class="muted" style="font-size:14px">/ ${d.attention_count}</span></div></div>
      <div class="kpi-card"><div class="kpi-top"><span>Tasks Done / Overdue</span>${icon("check", 14)}</div><div class="kpi-value">${d.tasks_summary.completed} <span class="muted" style="font-size:14px">/ ${d.tasks_summary.overdue || 0}</span></div></div>
      <div class="kpi-card"><div class="kpi-top"><span>AI Workflows Done</span>${icon("sparkles", 14)}</div><div class="kpi-value">${ai.workflows_completed} / ${ai.workflows_total}</div></div>
      <div class="kpi-card"><div class="kpi-top"><span>Focus (7 Days)</span>${icon("clock", 14)}</div><div class="kpi-value">${formatCompactDuration(d.focus.week_sec)}</div></div>
    </section>

    <div class="bento-grid">
      <div class="card span-6"><div class="card-header"><h2 class="card-title">${icon("projects", 15)}Projects by Status</h2></div>${barList(d.by_status)}</div>
      <div class="card span-6"><div class="card-header"><h2 class="card-title">${icon("barChart", 15)}Languages</h2></div>${barList(d.by_language, "success")}</div>

      <div class="card span-12">
        <div class="card-header"><h2 class="card-title">${icon("commit", 15)}30-Day Local Commit Trend</h2></div>
        ${d.commit_trend.some((b) => b.count > 0) ? `
          <div style="display:grid;grid-template-columns:repeat(${d.commit_trend.length},minmax(0,1fr));align-items:end;gap:4px;height:86px;padding-top:8px">
            ${d.commit_trend.map((b) => `<div title="${escapeHtml(b.date)}: ${b.count} commit(s)" style="height:${b.count > 0 ? Math.max(14, Math.round((b.count / maxCommit) * 100)) : 5}%;border-radius:3px 3px 1px 1px;background:${b.count > 0 ? "var(--accent)" : "var(--elevated)"}"></div>`).join("")}
          </div>
        ` : `<div class="muted" style="font-size:12px">No local commits in the last 30 days.</div>`}
      </div>

      <div class="card span-6"><div class="card-header"><h2 class="card-title">${icon("sparkles", 15)}AI Workflows by Agent</h2></div>${barList(ai.workflows_by_agent)}</div>
      <div class="card span-6"><div class="card-header"><h2 class="card-title">${icon("cpu", 15)}Agent Tasks by Status</h2></div>${barList(ai.agent_tasks_by_status, "warning")}</div>

      <div class="card span-6"><div class="card-header"><h2 class="card-title">${icon("fileText", 15)}Knowledge Base (${kb.entries_total})</h2></div>${barList(kb.kb_by_category)}</div>
      <div class="card span-6"><div class="card-header"><h2 class="card-title">${icon("terminal", 15)}Snippets (${kb.snippets_total}) &amp; Drafts (${kb.drafts_total})</h2></div>${barList(kb.snippets_by_language.length ? kb.snippets_by_language : kb.drafts_by_type, "success")}</div>
    </div>
  `;
}
