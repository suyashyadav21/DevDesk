/**
 * Overview Command Center (DevDesk v3.2.1) — compact multi-tier bento layout.
 * Integrates real data across Projects, Git, Tasks, Milestones, AI Agent Tasks,
 * AI Quotas, Handoffs, Knowledge Base, Workspaces, Focus & System Health.
 */

import { api } from "../api.js";
import { icon, langColor } from "../icons.js";
import { deterministicColor, navigate, state } from "../state.js";
import { escapeHtml, formatBytes, formatCompactDuration, formatRelativeTime, toast } from "../ui.js";

function greetingPrefix() {
  const h = new Date().getHours();
  if (h < 12) return "Good morning";
  if (h < 18) return "Good afternoon";
  return "Good evening";
}

function formatLocalHeadingDate(isoDate) {
  try {
    const d = isoDate ? new Date(`${isoDate}T12:00:00`) : new Date();
    return d.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric", year: "numeric" });
  } catch {
    return new Date().toDateString();
  }
}

function formatResetCountdown(iso) {
  if (!iso) return "";
  const diff = Date.parse(iso) - Date.now();
  if (Number.isNaN(diff)) return "";
  if (diff <= 0) return "reset due";
  const hrs = Math.floor(diff / 3600000);
  const days = Math.floor(hrs / 24);
  return days > 0 ? `${days}d ${hrs % 24}h` : `${hrs}h`;
}

export async function renderOverview(root, hooks) {
  let commitDays = Number(localStorage.getItem("devdesk_overview_days") || 14);
  if (![7, 14, 30].includes(commitDays)) commitDays = 14;

  const draw = async () => {
    let data;
    try {
      data = await api.get(`/api/dashboard?days=${commitDays}`);
    } catch (err) {
      root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>Failed to load Command Center: ${escapeHtml(err.message)}</span></div>`;
      return;
    }

    const w = data.widgets || {};
    const name = data.display_name || state.settings.display_name || "Suyash";
    const counts = data.counts || { projects: 0, attention: 0, pending_tasks: 0, commands: 0 };
    const lastOpened = data.last_opened;
    const attention = data.attention_projects || [];
    const recentProjects = data.recent_projects || [];
    const recentActivity = data.recent_activity || [];
    const commitSeries = data.commit_series || [];
    const pendingPreview = data.pending_tasks_preview || [];
    const upcomingMs = data.upcoming_milestones || [];
    const recentHandoffs = data.recent_handoffs || [];
    const quotas = data.quotas_summary || [];
    const agentTasks = data.agent_tasks_summary || [];
    const recentKb = data.recent_knowledge || [];
    const workspaces = data.workspaces_summary || [];
    const focus = data.focus || { today_sec: 0, week_sec: 0 };
    const storage = data.storage_summary || { total_bytes: 0, artifact_count: 0 };
    const sys = data.system_summary || {};
    const journal = data.journal_summary || { entry_count: 0 };

    const totalCommits = commitSeries.reduce((a, b) => a + b.count, 0);
    const maxCommit = Math.max(...commitSeries.map((b) => b.count), 1);

    root.innerHTML = `
      <!-- Tier 1: Compact Command Header -->
      <section style="display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap;margin-bottom:14px">
        <div>
          <div style="display:flex;align-items:center;gap:8px">
            <h1 class="page-title" style="font-size:21px;margin:0">${escapeHtml(greetingPrefix())}, ${escapeHtml(name)}</h1>
            <span class="badge mono" style="font-size:10.5px">${escapeHtml(formatLocalHeadingDate(data.local_date))}</span>
          </div>
          <div class="muted" style="font-size:12px;margin-top:2px">
            ${counts.projects} active project${counts.projects === 1 ? "" : "s"} · ${counts.attention} Git attention · ${counts.pending_tasks} pending task${counts.pending_tasks === 1 ? "" : "s"} · ${journal.entry_count} journal log${journal.entry_count === 1 ? "" : "s"} (7d)
          </div>
        </div>
        <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
          ${w.resume !== false && lastOpened
            ? `<button class="btn btn-primary btn-sm" type="button" data-nav="/project/${lastOpened.id}">${icon("arrowRight", 13)}Resume ${escapeHtml(lastOpened.name)}</button>`
            : `<button class="btn btn-primary btn-sm" type="button" id="heroDiscoverBtn">${icon("search", 13)}Discover</button>`}
          ${w.ai_handoff !== false ? `<button class="btn btn-sm" type="button" data-nav="/ai-handoff">${icon("sparkles", 13)}Handoff</button>` : ""}
          <button class="btn btn-sm" type="button" data-nav="/focus">${icon("clock", 13)}Focus</button>
          <button class="btn btn-ghost btn-sm" type="button" data-nav="/settings" title="Customize dashboard">${icon("settings", 13)}</button>
        </div>
      </section>

      <!-- Tier 2: Compact Metric Strip (5-up on wide screens) -->
      <section style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;margin-bottom:14px">
        <div class="kpi-card" style="padding:12px 14px" data-nav="/projects">
          <div class="kpi-top"><span>Projects</span>${icon("projects", 14)}</div>
          <div class="kpi-value" style="font-size:21px">${counts.projects}</div>
        </div>
        <div class="kpi-card" style="padding:12px 14px" data-nav="/git-activity">
          <div class="kpi-top"><span>Git Attention</span>${icon("alert", 14)}</div>
          <div class="kpi-value" style="font-size:21px;${counts.attention > 0 ? "color:var(--warning)" : "color:var(--success)"}">${counts.attention}</div>
        </div>
        <div class="kpi-card" style="padding:12px 14px" data-nav="/notes-tasks">
          <div class="kpi-top"><span>Tasks Open</span>${icon("tasks", 14)}</div>
          <div class="kpi-value" style="font-size:21px">${counts.pending_tasks}</div>
        </div>
        <div class="kpi-card" style="padding:12px 14px" data-nav="/focus">
          <div class="kpi-top"><span>Focus (Today / 7d)</span>${icon("clock", 14)}</div>
          <div class="kpi-value" style="font-size:17px">${formatCompactDuration(focus.today_sec)} <span class="muted" style="font-size:11.5px;font-weight:400">/ ${formatCompactDuration(focus.week_sec)}</span></div>
        </div>
        <div class="kpi-card" style="padding:12px 14px" data-nav="/system">
          <div class="kpi-top"><span>System</span>${icon("cpu", 14)}</div>
          <div class="kpi-value" style="font-size:16px">${sys.memory ? `${Math.round(sys.memory.percent)}% RAM` : "Ready"}${sys.devdesk_memory_bytes ? ` <span class="muted" style="font-size:11px;font-weight:400">· ${formatBytes(sys.devdesk_memory_bytes)}</span>` : ""}</div>
        </div>
      </section>

      <!-- Tier 3: Main Asymmetric Bento Grid -->
      <section class="bento-grid">
        <!-- Left Main Column: Continue Working + Commit Chart -->
        ${w.recent_projects !== false ? `
          <div class="card span-8" style="grid-column:span 8">
            <div class="card-header" style="margin-bottom:8px">
              <h2 class="card-title">${icon("projects", 15)}Continue Working</h2>
              <button class="btn btn-ghost btn-sm" type="button" data-nav="/projects">All projects</button>
            </div>
            ${recentProjects.length ? `
              <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:8px">
                ${recentProjects.slice(0, 4).map((p) => {
                  const git = p.git || {};
                  const primaryLang = (p.languages || [])[0];
                  const bg = p.color || deterministicColor(p.name);
                  return `
                    <div class="list-row" data-nav="/project/${p.id}" style="cursor:pointer;padding:10px">
                      <span class="proj-avatar" style="background:${bg}">${escapeHtml(p.name.slice(0, 1).toUpperCase())}</span>
                      <div class="list-row-main">
                        <div class="list-row-title truncate">${escapeHtml(p.name)}</div>
                        <div class="list-row-sub">
                          ${primaryLang ? `<span class="lang-dot" style="background:${langColor(primaryLang)}"></span>` : ""}
                          <span class="mono">${git.is_git ? escapeHtml(git.branch || "HEAD") : "local"}</span>
                          ${p.pending_tasks ? `· ${p.pending_tasks}t` : ""}
                        </div>
                      </div>
                      <span class="badge ${git.is_git ? (git.needs_attention ? "badge-warning" : "badge-success") : ""}" style="font-size:10px">${git.is_git ? (git.needs_attention ? "Attn" : "Clean") : "Dir"}</span>
                    </div>
                  `;
                }).join("")}
              </div>
            ` : `<div class="muted" style="font-size:12px">No projects registered yet. Click Discover to scan your workspace.</div>`}
          </div>
        ` : ""}

        <!-- Right Column: Git Attention -->
        ${w.attention !== false ? `
          <div class="card" style="grid-column:span 4">
            <div class="card-header" style="margin-bottom:8px">
              <h2 class="card-title">${icon("alert", 15)}Attention</h2>
              <button class="btn btn-ghost btn-sm" type="button" data-nav="/git-activity">Git Intel</button>
            </div>
            ${attention.length ? `
              <div class="list-stack">
                ${attention.slice(0, 4).map((p) => `
                  <div class="list-row" data-nav="/project/${p.id}" style="cursor:pointer;padding:7px 9px">
                    <div class="list-row-main">
                      <div class="list-row-title truncate" style="font-size:12.5px">${escapeHtml(p.name)}</div>
                      <div class="list-row-sub" style="font-size:10.5px">${escapeHtml((p.git?.attention_reasons || []).join(" · "))}</div>
                    </div>
                  </div>
                `).join("")}
              </div>
            ` : `<div class="muted" style="font-size:12px;display:flex;align-items:center;gap:6px;padding:6px 0"><span style="color:var(--success)">${icon("check", 14)}</span>All repositories are clean.</div>`}
          </div>
        ` : ""}

        <!-- Commit Activity Chart -->
        ${w.commit_heatmap !== false ? `
          <div class="card span-12">
            <div class="card-header" style="margin-bottom:8px">
              <h2 class="card-title">${icon("commit", 15)}Local Commit Activity <span class="badge">${totalCommits}</span></h2>
              <div class="segmented">
                ${[7, 14, 30].map((d) => `<button type="button" class="seg-btn ${commitDays === d ? "active" : ""}" data-cdays="${d}">${d}d</button>`).join("")}
              </div>
            </div>
            ${totalCommits > 0 ? `
              <div style="display:grid;grid-template-columns:repeat(${commitSeries.length},minmax(0,1fr));align-items:end;gap:4px;height:68px">
                ${commitSeries.map((b, idx) => {
                  const pct = b.count > 0 ? Math.max(18, Math.round((b.count / maxCommit) * 100)) : 5;
                  const showLbl = commitDays <= 14 || idx === 0 || idx === commitSeries.length - 1 || idx % 5 === 0;
                  return `<div class="commit-bar-col" title="${escapeHtml(b.date)}: ${b.count} commit(s)"><div class="commit-bar ${b.count > 0 ? "has-commits" : ""}" style="height:${pct}%"></div><span class="commit-bar-lbl">${showLbl ? escapeHtml(b.date.slice(8)) : ""}</span></div>`;
                }).join("")}
              </div>
            ` : `<div class="muted" style="font-size:12px">No local commits in the last ${commitDays} days.</div>`}
          </div>
        ` : ""}

        <!-- Tasks & Milestones -->
        ${w.pending_tasks !== false ? `
          <div class="card span-6">
            <div class="card-header" style="margin-bottom:8px">
              <h2 class="card-title">${icon("tasks", 15)}Tasks &amp; Milestones</h2>
              <button class="btn btn-ghost btn-sm" type="button" data-nav="/notes-tasks">Kanban</button>
            </div>
            ${pendingPreview.length ? `
              <div class="list-stack">
                ${pendingPreview.slice(0, 4).map((t) => `
                  <div class="list-row" data-nav="/project/${t.project_id}" style="cursor:pointer;padding:7px 9px">
                    <div class="list-row-main">
                      <div class="list-row-title truncate" style="font-size:12.5px">${escapeHtml(t.title)}</div>
                      <div class="list-row-sub">${escapeHtml(t.project_name)}${t.due_date ? ` · ${escapeHtml(t.due_date)}` : ""}</div>
                    </div>
                    <span class="badge ${t.is_overdue || t.priority === "high" ? "badge-error" : ""}" style="font-size:10px">${t.is_overdue ? "overdue" : escapeHtml(t.priority)}</span>
                  </div>
                `).join("")}
              </div>
            ` : `<div class="muted" style="font-size:12px">No pending tasks.</div>`}
            ${upcomingMs.length ? `<div style="margin-top:10px;padding-top:8px;border-top:1px solid var(--border-subtle)">${upcomingMs.slice(0, 2).map((m) => `<div style="margin-bottom:6px"><div style="display:flex;justify-content:space-between;font-size:11px;margin-bottom:3px"><span>${escapeHtml(m.title)}</span><span class="mono muted">${m.progress_pct}%</span></div><div class="progress-track"><div class="progress-fill" style="width:${m.progress_pct}%"></div></div></div>`).join("")}</div>` : ""}
          </div>
        ` : ""}

        <!-- AI Workflows: Quotas + Agent Tasks + Handoffs -->
        <div class="card span-6">
          <div class="card-header" style="margin-bottom:8px">
            <h2 class="card-title">${icon("sparkles", 15)}AI Workflows &amp; Quotas</h2>
            <div style="display:flex;gap:4px">
              <button class="btn btn-ghost btn-sm" type="button" data-nav="/ai-quotas">Quotas</button>
              <button class="btn btn-ghost btn-sm" type="button" data-nav="/ai-agents">Agents</button>
            </div>
          </div>
          ${quotas.length ? `
            <div class="list-stack" style="margin-bottom:8px">
              ${quotas.slice(0, 3).map((q) => {
                const rem = Math.max(0, Math.round(100 - Number(q.usage_percent || 0)));
                return `<div><div style="display:flex;justify-content:space-between;font-size:11.5px;margin-bottom:3px"><span>${escapeHtml(q.service_name)}</span><span class="mono muted">${rem}% left${q.reset_at ? ` · ${escapeHtml(formatResetCountdown(q.reset_at))}` : ""}</span></div><div class="progress-track"><div class="progress-fill ${q.is_low ? "error" : "success"}" style="width:${rem}%"></div></div></div>`;
              }).join("")}
            </div>
          ` : ""}
          ${agentTasks.length ? `
            <div class="list-stack">
              ${agentTasks.slice(0, 2).map((t) => `<div class="list-row" data-nav="/ai-agents" style="cursor:pointer;padding:6px 9px"><div class="list-row-main"><div class="list-row-title truncate" style="font-size:12px">${escapeHtml(t.objective)}</div><div class="list-row-sub">${escapeHtml(t.agent_id)}</div></div><span class="badge">${escapeHtml(t.status)}</span></div>`).join("")}
            </div>
          ` : ""}
          ${!quotas.length && !agentTasks.length && !recentHandoffs.length ? `<div class="muted" style="font-size:12px">No AI quotas or agent tasks logged yet. <button class="crumb-link" type="button" data-nav="/ai-handoff">Create a handoff →</button></div>` : ""}
          ${recentHandoffs.length ? `<div class="muted" style="font-size:11px;margin-top:8px">Latest handoff: <strong>${escapeHtml(recentHandoffs[0].project_name)}</strong> (${escapeHtml(recentHandoffs[0].handoff_type)}) · ${escapeHtml(formatRelativeTime(recentHandoffs[0].created_at))}</div>` : ""}
        </div>

        <!-- Recent Commits & Knowledge -->
        ${w.git_activity !== false ? `
          <div class="card span-6">
            <div class="card-header" style="margin-bottom:8px">
              <h2 class="card-title">${icon("git", 15)}Recent Commits</h2>
              <button class="btn btn-ghost btn-sm" type="button" data-nav="/git-activity">Timeline</button>
            </div>
            ${recentActivity.length ? `
              <div class="list-stack">
                ${recentActivity.slice(0, 4).map((c) => `
                  <div class="list-row" data-nav="/project/${c.project_id}" style="cursor:pointer;padding:7px 9px">
                    <div class="list-row-main">
                      <div class="list-row-title truncate" style="font-size:12.5px">${escapeHtml(c.subject)}</div>
                      <div class="list-row-sub">${escapeHtml(c.project_name)} · <span class="mono">${escapeHtml(c.short_hash)}</span></div>
                    </div>
                    <span class="muted" style="font-size:11px;white-space:nowrap">${escapeHtml(formatRelativeTime(c.date))}</span>
                  </div>
                `).join("")}
              </div>
            ` : `<div class="muted" style="font-size:12px">No commit history recorded yet.</div>`}
          </div>
        ` : ""}

        <div class="card span-6">
          <div class="card-header" style="margin-bottom:8px">
            <h2 class="card-title">${icon("fileText", 15)}Knowledge &amp; Workspaces</h2>
            <div style="display:flex;gap:4px">
              <button class="btn btn-ghost btn-sm" type="button" data-nav="/knowledge">KB</button>
              <button class="btn btn-ghost btn-sm" type="button" data-nav="/launcher">Launcher</button>
            </div>
          </div>
          ${workspaces.length ? `
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px">
              ${workspaces.map((ws) => `<button class="btn btn-sm" type="button" data-launch-ws="${ws.id}">${icon("play", 11)}${escapeHtml(ws.name)}</button>`).join("")}
            </div>
          ` : ""}
          ${recentKb.length ? `
            <div class="list-stack">
              ${recentKb.slice(0, 3).map((k) => `<div class="list-row" data-nav="/knowledge" style="cursor:pointer;padding:6px 9px"><div class="list-row-main"><div class="list-row-title truncate" style="font-size:12px">${escapeHtml(k.title)}</div></div><span class="badge">${escapeHtml(k.category)}</span></div>`).join("")}
            </div>
          ` : `<div class="muted" style="font-size:12px">No knowledge entries or launch profiles yet.</div>`}
          ${storage.artifact_count ? `<div class="muted" style="font-size:11px;margin-top:8px">Storage: ${formatBytes(storage.total_bytes)} across ${storage.artifact_count} artifact dir(s)</div>` : ""}
        </div>
      </section>
    `;

    root.querySelectorAll("[data-nav]").forEach((el) => el.addEventListener("click", () => navigate(el.getAttribute("data-nav"))));
    root.querySelector("#heroDiscoverBtn")?.addEventListener("click", () => hooks.discoverProjects?.());
    root.querySelectorAll("[data-cdays]").forEach((btn) => {
      btn.addEventListener("click", () => {
        commitDays = Number(btn.getAttribute("data-cdays"));
        localStorage.setItem("devdesk_overview_days", String(commitDays));
        draw();
      });
    });
    root.querySelectorAll("[data-launch-ws]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const res = await api.post(`/api/workspaces/${btn.getAttribute("data-launch-ws")}/launch`, {});
          toast(`Launched: ${(res.launched || []).join(", ") || "none"}`, "success");
        } catch (err) { toast(err.message, "error"); }
      });
    });
  };

  await draw();
}
