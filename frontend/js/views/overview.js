/**
 * Overview Bento Dashboard (DevDesk v2.1) — compact, real data, local dates,
 * commit range selector, recent handoffs, upcoming milestones & system summary.
 */

import { api } from "../api.js";
import { icon, langColor } from "../icons.js";
import { deterministicColor, navigate, state } from "../state.js";
import { escapeHtml, formatBytes, formatCompactDuration, formatRelativeTime } from "../ui.js";

function greetingPrefix() {
  const h = new Date().getHours();
  if (h < 12) return "Good morning";
  if (h < 18) return "Good afternoon";
  return "Good evening";
}

function formatLocalHeadingDate(isoDate) {
  try {
    const d = isoDate ? new Date(`${isoDate}T12:00:00`) : new Date();
    return d.toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric", year: "numeric" });
  } catch {
    return new Date().toDateString();
  }
}

export async function renderOverview(root, hooks) {
  let commitDays = Number(localStorage.getItem("devdesk_overview_days") || 14);
  if (![7, 14, 30].includes(commitDays)) commitDays = 14;

  const draw = async () => {
    let data;
    try {
      data = await api.get(`/api/dashboard?days=${commitDays}`);
    } catch (err) {
      root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>Failed to load dashboard: ${escapeHtml(err.message)}</span></div>`;
      return;
    }

    const w = data.widgets || {};
    const order = Array.isArray(data.widget_order) && data.widget_order.length
      ? data.widget_order
      : ["commit_heatmap", "pinned", "recent_projects", "attention", "git_activity", "pending_tasks", "recent_handoffs", "storage_summary", "system_health"];

    const name = data.display_name || state.settings.display_name || "Suyash";
    const counts = data.counts || { projects: 0, attention: 0, pending_tasks: 0, commands: 0 };
    const lastOpened = data.last_opened;
    const attention = data.attention_projects || [];
    const pinned = data.pinned_projects || [];
    const recentProjects = data.recent_projects || [];
    const recentActivity = data.recent_activity || [];
    const commitSeries = data.commit_series || [];
    const pendingPreview = data.pending_tasks_preview || [];
    const upcomingMs = data.upcoming_milestones || [];
    const recentHandoffs = data.recent_handoffs || [];
    const focus = data.focus || { today_sec: 0, week_sec: 0 };
    const storage = data.storage_summary || { total_bytes: 0, artifact_count: 0 };
    const sys = data.system_summary || {};

    const totalCommitsInRange = commitSeries.reduce((a, b) => a + b.count, 0);
    const maxCommit = Math.max(...commitSeries.map((b) => b.count), 1);

    const widgetMap = {
      commit_heatmap: () => {
        if (w.commit_heatmap === false) return "";
        return `
          <div class="card span-12">
            <div class="card-header" style="margin-bottom:8px">
              <h2 class="card-title">${icon("commit", 15)}Local Commit Activity <span class="badge">${totalCommitsInRange} commit${totalCommitsInRange === 1 ? "" : "s"}</span></h2>
              <div class="segmented" role="group" aria-label="Commit range">
                ${[7, 14, 30].map((d) => `<button type="button" class="seg-btn ${commitDays === d ? "active" : ""}" data-cdays="${d}">${d}d</button>`).join("")}
              </div>
            </div>
            ${totalCommitsInRange > 0 ? `
              <div style="display:grid;grid-template-columns:repeat(${commitSeries.length},minmax(0,1fr));align-items:end;gap:4px;height:78px;padding-top:6px">
                ${commitSeries.map((b, idx) => {
                  const pct = b.count > 0 ? Math.max(16, Math.round((b.count / maxCommit) * 100)) : 5;
                  const showLbl = commitDays <= 14 || idx === 0 || idx === commitSeries.length - 1 || idx % 5 === 0;
                  return `
                    <div class="commit-bar-col" title="${escapeHtml(b.date)}: ${b.count} commit(s)">
                      <div class="commit-bar ${b.count > 0 ? "has-commits" : ""}" style="height:${pct}%"></div>
                      <span class="commit-bar-lbl">${showLbl ? escapeHtml(b.date.slice(8)) : ""}</span>
                    </div>
                  `;
                }).join("")}
              </div>
              <div class="muted" style="display:flex;justify-content:space-between;font-size:10px;margin-top:4px">
                <span>${escapeHtml(commitSeries[0]?.date || "")}</span>
                <span>Local timezone · ${escapeHtml(commitSeries[commitSeries.length - 1]?.date || "")}</span>
              </div>
            ` : `<div class="muted" style="font-size:12px">No local commits in the last ${commitDays} days.</div>`}
          </div>
        `;
      },
      pinned: () => {
        if (w.pinned === false || !pinned.length) return "";
        return `
          <div class="card span-12">
            <div class="card-header" style="margin-bottom:8px"><h2 class="card-title">${icon("pin", 15)}Pinned Projects</h2></div>
            <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:8px">
              ${pinned.map((p) => {
                const bg = p.color || deterministicColor(p.name);
                return `
                  <div class="list-row" data-nav="/project/${p.id}" style="cursor:pointer">
                    <span class="proj-avatar" style="background:${bg}">${escapeHtml(p.name.slice(0, 1).toUpperCase())}</span>
                    <div class="list-row-main">
                      <div class="list-row-title truncate">${escapeHtml(p.name)}</div>
                      <div class="list-row-sub mono">${escapeHtml(p.git?.branch || "local")}</div>
                    </div>
                    <span class="badge ${p.git?.needs_attention ? "badge-warning" : "badge-success"}">${p.git?.needs_attention ? "Attn" : "Clean"}</span>
                  </div>
                `;
              }).join("")}
            </div>
          </div>
        `;
      },
      recent_projects: () => {
        if (w.recent_projects === false) return "";
        return `
          <div class="card span-7">
            <div class="card-header">
              <h2 class="card-title">${icon("projects", 15)}Continue Working</h2>
              <button class="btn btn-ghost btn-sm" type="button" data-nav="/projects">View all</button>
            </div>
            ${recentProjects.length ? `
              <div class="list-stack">
                ${recentProjects.map((p) => {
                  const git = p.git || {};
                  const primaryLang = (p.languages || [])[0];
                  const bg = p.color || deterministicColor(p.name);
                  return `
                    <div class="list-row" data-nav="/project/${p.id}" style="cursor:pointer">
                      <span class="proj-avatar" style="background:${bg}">${escapeHtml(p.name.slice(0, 1).toUpperCase())}</span>
                      <div class="list-row-main">
                        <div class="list-row-title">
                          <span class="truncate">${escapeHtml(p.name)}</span>
                          ${primaryLang ? `<span class="badge" style="height:17px;font-size:10px"><span class="lang-dot" style="background:${langColor(primaryLang)}"></span>${escapeHtml(primaryLang)}</span>` : ""}
                        </div>
                        <div class="list-row-sub">
                          ${git.is_git ? `<span class="mono">${escapeHtml(git.branch || "HEAD")}</span>` : `<span>${p.exists ? "Local" : "Missing"}</span>`}
                          ${p.pending_tasks ? `<span>· ${p.pending_tasks} task(s)</span>` : ""}
                          ${p.last_opened_at ? `<span>· ${escapeHtml(formatRelativeTime(p.last_opened_at))}</span>` : ""}
                        </div>
                      </div>
                      <span class="badge ${git.is_git ? (git.needs_attention ? "badge-warning" : "badge-success") : ""}">${git.is_git ? (git.needs_attention ? "Attention" : "Clean") : "Local"}</span>
                    </div>
                  `;
                }).join("")}
              </div>
            ` : `<div class="muted">No projects registered yet. Click Discover Projects to begin.</div>`}
          </div>
        `;
      },
      attention: () => {
        if (w.attention === false) return "";
        return `
          <div class="card span-5">
            <div class="card-header">
              <h2 class="card-title">${icon("alert", 15)}Needs Git Attention</h2>
              <button class="btn btn-ghost btn-sm" type="button" data-nav="/git-activity">Git Intel</button>
            </div>
            ${attention.length ? `
              <div class="list-stack">
                ${attention.map((p) => `
                  <div class="list-row" data-nav="/project/${p.id}" style="cursor:pointer">
                    <div class="list-row-main">
                      <div class="list-row-title truncate">${escapeHtml(p.name)}</div>
                      <div class="list-row-sub">${escapeHtml((p.git?.attention_reasons || []).join(" · "))}</div>
                    </div>
                    <span class="badge badge-warning mono">${escapeHtml(p.git?.branch || "")}</span>
                  </div>
                `).join("")}
              </div>
            ` : `<div class="muted" style="font-size:12px;padding:8px 0">All tracked repositories are clean.</div>`}
          </div>
        `;
      },
      git_activity: () => {
        if (w.git_activity === false) return "";
        return `
          <div class="card span-7">
            <div class="card-header">
              <h2 class="card-title">${icon("git", 15)}Recent Workspace Activity</h2>
              <button class="btn btn-ghost btn-sm" type="button" data-nav="/git-activity">Timeline</button>
            </div>
            ${recentActivity.length ? `
              <div class="list-stack">
                ${recentActivity.slice(0, 5).map((c) => `
                  <div class="list-row" data-nav="/project/${c.project_id}" style="cursor:pointer">
                    <div class="list-row-main">
                      <div class="list-row-title truncate">${escapeHtml(c.subject)}</div>
                      <div class="list-row-sub"><span>${escapeHtml(c.project_name)}</span><span class="mono">${escapeHtml(c.short_hash)}</span></div>
                    </div>
                    <span class="muted" style="font-size:11px;white-space:nowrap">${escapeHtml(formatRelativeTime(c.date))}</span>
                  </div>
                `).join("")}
              </div>
            ` : `<div class="muted" style="font-size:12px">No commits recorded yet.</div>`}
          </div>
        `;
      },
      pending_tasks: () => {
        if (w.pending_tasks === false) return "";
        return `
          <div class="card span-5">
            <div class="card-header">
              <h2 class="card-title">${icon("tasks", 15)}Tasks &amp; Milestones</h2>
              <button class="btn btn-ghost btn-sm" type="button" data-nav="/notes-tasks">Manage</button>
            </div>
            ${pendingPreview.length ? `
              <div class="list-stack">
                ${pendingPreview.slice(0, 4).map((t) => `
                  <div class="list-row" data-nav="/project/${t.project_id}" style="cursor:pointer">
                    <div class="list-row-main">
                      <div class="list-row-title truncate">${escapeHtml(t.title)}</div>
                      <div class="list-row-sub">${escapeHtml(t.project_name)}${t.due_date ? ` · due ${escapeHtml(t.due_date)}` : ""}</div>
                    </div>
                    <span class="badge ${t.is_overdue ? "badge-error" : t.priority === "high" ? "badge-error" : ""}">${t.is_overdue ? "overdue" : escapeHtml(t.priority)}</span>
                  </div>
                `).join("")}
              </div>
            ` : `<div class="muted" style="font-size:12px">No pending tasks.</div>`}
            ${upcomingMs.length ? `
              <div style="margin-top:10px;padding-top:10px;border-top:1px solid var(--border-subtle)">
                ${upcomingMs.slice(0, 2).map((m) => `
                  <div style="margin-bottom:6px">
                    <div style="display:flex;justify-content:space-between;font-size:11.5px;margin-bottom:3px"><span>${escapeHtml(m.title)}</span><span class="mono muted">${m.progress_pct}%</span></div>
                    <div class="progress-track"><div class="progress-fill" style="width:${m.progress_pct}%"></div></div>
                  </div>
                `).join("")}
              </div>
            ` : ""}
          </div>
        `;
      },
      recent_handoffs: () => {
        if (w.recent_handoffs === false || !recentHandoffs.length) return "";
        return `
          <div class="card span-12">
            <div class="card-header" style="margin-bottom:8px">
              <h2 class="card-title">${icon("sparkles", 15)}Recent AI Handoffs</h2>
              <button class="btn btn-ghost btn-sm" type="button" data-nav="/ai-handoff">Open Center</button>
            </div>
            <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:8px">
              ${recentHandoffs.map((h) => `
                <div class="list-row" data-nav="/ai-handoff/${h.project_id || ""}" style="cursor:pointer">
                  <div class="list-row-main">
                    <div class="list-row-title truncate">${escapeHtml(h.project_name)} · ${escapeHtml(h.handoff_type)}</div>
                    <div class="list-row-sub">${escapeHtml(h.agent_profile)} · ~${Number(h.approx_tokens || 0).toLocaleString()} tokens</div>
                  </div>
                  <span class="muted" style="font-size:11px">${escapeHtml(formatRelativeTime(h.created_at))}</span>
                </div>
              `).join("")}
            </div>
          </div>
        `;
      },
      storage_summary: () => {
        if (w.storage_summary === false) return "";
        return `
          <div class="card span-6" data-nav="/storage" style="cursor:pointer">
            <div class="card-header" style="margin-bottom:4px"><h2 class="card-title">${icon("hardDrive", 15)}Storage Intelligence</h2><span class="badge">Read-only</span></div>
            <div class="secondary" style="font-size:12.5px">${storage.artifact_count ? `${formatBytes(storage.total_bytes)} across ${storage.artifact_count} scanned artifact dir(s)` : "No storage scan run yet. Click to analyze artifacts."}</div>
          </div>
        `;
      },
      system_health: () => {
        if (w.system_health === false) return "";
        const memPct = sys.memory ? `${Math.round(sys.memory.percent)}% RAM` : "System ready";
        const devRam = sys.devdesk_memory_bytes ? ` · DevDesk ${formatBytes(sys.devdesk_memory_bytes)}` : "";
        return `
          <div class="card span-6" data-nav="/system" style="cursor:pointer">
            <div class="card-header" style="margin-bottom:4px"><h2 class="card-title">${icon("cpu", 15)}System Overview</h2><span class="badge badge-success">Live</span></div>
            <div class="secondary" style="font-size:12.5px">${memPct}${devRam}${sys.disk ? ` · ${formatBytes(sys.disk.free_bytes)} free on C:\\` : ""}</div>
          </div>
        `;
      },
    };

    root.innerHTML = `
      <section class="hero-banner" style="padding:16px 20px">
        <div>
          <div class="muted" style="font-size:11.5px;margin-bottom:2px">${escapeHtml(formatLocalHeadingDate(data.local_date))}</div>
          <h1 class="hero-greeting" style="font-size:21px">${escapeHtml(greetingPrefix())}, ${escapeHtml(name)}</h1>
        </div>
        <div class="hero-actions">
          ${w.resume !== false && lastOpened
            ? `<button class="btn btn-primary btn-sm" type="button" data-nav="/project/${lastOpened.id}">${icon("arrowRight", 13)}Resume ${escapeHtml(lastOpened.name)}</button>`
            : `<button class="btn btn-primary btn-sm" type="button" id="heroDiscoverBtn">${icon("search", 13)}Discover Projects</button>`}
          ${w.ai_handoff !== false ? `<button class="btn btn-sm" type="button" data-nav="/ai-handoff">${icon("sparkles", 13)}AI Handoff</button>` : ""}
          <button class="btn btn-sm" type="button" data-nav="/focus">${icon("clock", 13)}Focus Mode</button>
          <button class="btn btn-ghost btn-sm" type="button" data-nav="/settings" title="Customize widgets">${icon("settings", 13)}</button>
        </div>
      </section>

      <section class="kpi-grid" aria-label="Workspace metrics">
        <div class="kpi-card" data-nav="/projects" role="button" tabindex="0">
          <div class="kpi-top"><span>Projects</span>${icon("projects", 14)}</div>
          <div class="kpi-value" style="font-size:22px">${counts.projects}</div>
        </div>
        <div class="kpi-card" data-nav="/git-activity" role="button" tabindex="0">
          <div class="kpi-top"><span>Git Attention</span>${icon("alert", 14)}</div>
          <div class="kpi-value" style="font-size:22px;${counts.attention > 0 ? "color:var(--warning)" : ""}">${counts.attention}</div>
        </div>
        <div class="kpi-card" data-nav="/notes-tasks" role="button" tabindex="0">
          <div class="kpi-top"><span>Pending Tasks</span>${icon("tasks", 14)}</div>
          <div class="kpi-value" style="font-size:22px">${counts.pending_tasks}</div>
        </div>
        <div class="kpi-card" data-nav="/focus" role="button" tabindex="0">
          <div class="kpi-top"><span>Focus Today / 7d</span>${icon("clock", 14)}</div>
          <div class="kpi-value" style="font-size:19px">${formatCompactDuration(focus.today_sec)} <span class="muted" style="font-size:12px;font-weight:400">/ ${formatCompactDuration(focus.week_sec)}</span></div>
        </div>
      </section>

      <section class="bento-grid">
        ${order.map((id) => (widgetMap[id] ? widgetMap[id]() : "")).join("")}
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
  };

  await draw();
}
