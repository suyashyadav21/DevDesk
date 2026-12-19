/**
 * Overview Bento Dashboard (DevDesk v2.0) — strictly real local data + widget toggles.
 */

import { api } from "../api.js";
import { icon, langColor } from "../icons.js";
import { navigate, state } from "../state.js";
import { escapeHtml, formatBytes, formatCompactDuration, formatRelativeTime, toast } from "../ui.js";

function greetingPrefix() {
  const h = new Date().getHours();
  if (h < 12) return "Good morning";
  if (h < 18) return "Good afternoon";
  return "Good evening";
}

export async function renderOverview(root, hooks) {
  let data;
  try {
    data = await api.get("/api/dashboard");
  } catch (err) {
    root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>Failed to load dashboard: ${escapeHtml(err.message)}</span></div>`;
    return;
  }

  const w = data.widgets || {};
  const name = data.display_name || state.settings.display_name || "Suyash";
  const counts = data.counts || { projects: 0, attention: 0, pending_tasks: 0, commands: 0 };
  const lastOpened = data.last_opened;
  const attention = data.attention_projects || [];
  const pinned = data.pinned_projects || [];
  const recentProjects = data.recent_projects || [];
  const recentActivity = data.recent_activity || [];
  const commitSeries = data.commit_series || [];
  const pendingPreview = data.pending_tasks_preview || [];
  const focus = data.focus || { today_sec: 0, week_sec: 0 };
  const storage = data.storage_summary || { total_bytes: 0, artifact_count: 0 };

  const maxCommit = commitSeries.length ? Math.max(...commitSeries.map((b) => b.count), 1) : 1;

  root.innerHTML = `
    <section class="hero-banner">
      <div>
        <h1 class="hero-greeting">${escapeHtml(greetingPrefix())}, ${escapeHtml(name)}</h1>
        <p class="hero-sub">
          ${counts.projects === 0
            ? "Your developer operating center is ready. Discover repositories to populate your desk."
            : `${counts.projects} active project${counts.projects === 1 ? "" : "s"} · ${counts.attention} need Git attention · ${counts.pending_tasks} pending task${counts.pending_tasks === 1 ? "" : "s"}`}
        </p>
      </div>
      <div class="hero-actions">
        ${w.resume !== false && lastOpened ? `
          <button class="btn btn-primary" type="button" data-nav="/project/${lastOpened.id}">${icon("arrowRight", 14)}Resume ${escapeHtml(lastOpened.name)}</button>
        ` : `
          <button class="btn btn-primary" type="button" id="heroDiscoverBtn">${icon("search", 14)}Discover Projects</button>
        `}
        ${w.ai_handoff !== false ? `<button class="btn" type="button" data-nav="/ai-handoff">${icon("sparkles", 14)}AI Handoff</button>` : ""}
        <button class="btn" type="button" data-nav="/focus">${icon("clock", 14)}Focus Mode</button>
      </div>
    </section>

    <section class="kpi-grid" aria-label="Workspace metrics">
      <div class="kpi-card" data-nav="/projects" role="button" tabindex="0">
        <div class="kpi-top"><span>Active Projects</span>${icon("projects", 15)}</div>
        <div class="kpi-value">${counts.projects}</div>
      </div>
      <div class="kpi-card" data-nav="/git-activity" role="button" tabindex="0">
        <div class="kpi-top"><span>Git Attention</span>${icon("alert", 15)}</div>
        <div class="kpi-value" style="${counts.attention > 0 ? "color:var(--warning)" : ""}">${counts.attention}</div>
      </div>
      <div class="kpi-card" data-nav="/notes-tasks" role="button" tabindex="0">
        <div class="kpi-top"><span>Pending Tasks</span>${icon("tasks", 15)}</div>
        <div class="kpi-value">${counts.pending_tasks}</div>
      </div>
      ${w.focus_summary !== false ? `
        <div class="kpi-card" data-nav="/focus" role="button" tabindex="0">
          <div class="kpi-top"><span>Focus Today / 7d</span>${icon("clock", 15)}</div>
          <div class="kpi-value" style="font-size:20px">${formatCompactDuration(focus.today_sec)} <span class="muted" style="font-size:13px;font-weight:400">/ ${formatCompactDuration(focus.week_sec)}</span></div>
        </div>
      ` : `
        <div class="kpi-card" data-nav="/command-vault" role="button" tabindex="0">
          <div class="kpi-top"><span>Saved Commands</span>${icon("terminal", 15)}</div>
          <div class="kpi-value">${counts.commands}</div>
        </div>
      `}
    </section>

    <section class="bento-grid">
      ${w.commit_heatmap !== false && commitSeries.length ? `
        <div class="card span-12">
          <div class="card-header">
            <h2 class="card-title">${icon("commit", 15)}Commit Activity (Last 14 Days)</h2>
            <span class="badge">Local Git history</span>
          </div>
          <div class="commit-bars">
            ${commitSeries.map((b) => {
              const pct = b.count > 0 ? Math.max(14, Math.round((b.count / maxCommit) * 100)) : 6;
              return `<div class="commit-bar-col" title="${escapeHtml(b.date)}: ${b.count} commit(s)"><div class="commit-bar ${b.count > 0 ? "has-commits" : ""}" style="height:${pct}%"></div><span class="commit-bar-lbl">${escapeHtml(b.date.slice(8))}</span></div>`;
            }).join("")}
          </div>
        </div>
      ` : ""}

      ${pinned.length ? `
        <div class="card span-12">
          <div class="card-header"><h2 class="card-title">${icon("pin", 15)}Pinned Projects</h2></div>
          <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px">
            ${pinned.map((p) => `
              <div class="list-row" data-nav="/project/${p.id}" style="cursor:pointer">
                <div class="list-row-main">
                  <div class="list-row-title truncate">${escapeHtml(p.name)}</div>
                  <div class="list-row-sub mono">${escapeHtml(p.git?.branch || "local")}</div>
                </div>
                <span class="badge ${p.git?.needs_attention ? "badge-warning" : "badge-success"}">${p.git?.needs_attention ? "Attn" : "Clean"}</span>
              </div>
            `).join("")}
          </div>
        </div>
      ` : ""}

      ${w.recent_projects !== false ? `
        <div class="card span-7">
          <div class="card-header">
            <h2 class="card-title">${icon("projects", 15)}Recently Accessed Projects</h2>
            <button class="btn btn-ghost btn-sm" type="button" data-nav="/projects">View all</button>
          </div>
          ${recentProjects.length ? `
            <div class="list-stack">
              ${recentProjects.map((p) => {
                const git = p.git || {};
                const primaryLang = (p.languages || [])[0];
                return `
                  <div class="list-row" data-nav="/project/${p.id}" style="cursor:pointer">
                    <div class="list-row-main">
                      <div class="list-row-title">
                        ${primaryLang ? `<span class="lang-dot" style="background:${langColor(primaryLang)}"></span>` : ""}
                        <span class="truncate">${escapeHtml(p.name)}</span>
                      </div>
                      <div class="list-row-sub">
                        ${git.is_git ? `<span class="mono">${escapeHtml(git.branch || "HEAD")}</span>` : `<span>${p.exists ? "No Git" : "Missing"}</span>`}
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
      ` : ""}

      ${w.attention !== false ? `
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
          ` : `<div class="empty-state" style="padding:20px"><div class="empty-title" style="color:var(--success)">All repositories clean</div></div>`}
        </div>
      ` : ""}

      ${w.git_activity !== false ? `
        <div class="card span-7">
          <div class="card-header">
            <h2 class="card-title">${icon("git", 15)}Recent Git Activity</h2>
            <button class="btn btn-ghost btn-sm" type="button" data-nav="/git-activity">Timeline</button>
          </div>
          ${recentActivity.length ? `
            <div class="list-stack">
              ${recentActivity.slice(0, 6).map((c) => `
                <div class="list-row" data-nav="/project/${c.project_id}" style="cursor:pointer">
                  <div class="list-row-main">
                    <div class="list-row-title truncate">${escapeHtml(c.subject)}</div>
                    <div class="list-row-sub"><span>${escapeHtml(c.project_name)}</span><span class="mono">${escapeHtml(c.short_hash)}</span></div>
                  </div>
                  <span class="muted" style="font-size:11px;white-space:nowrap">${escapeHtml(formatRelativeTime(c.date))}</span>
                </div>
              `).join("")}
            </div>
          ` : `<div class="muted">No commit history recorded yet.</div>`}
        </div>
      ` : ""}

      ${w.pending_tasks !== false ? `
        <div class="card span-5">
          <div class="card-header">
            <h2 class="card-title">${icon("tasks", 15)}Pending Tasks</h2>
            <button class="btn btn-ghost btn-sm" type="button" data-nav="/notes-tasks">Manage</button>
          </div>
          ${pendingPreview.length ? `
            <div class="list-stack">
              ${pendingPreview.map((t) => `
                <div class="list-row" data-nav="/project/${t.project_id}" style="cursor:pointer">
                  <div class="list-row-main">
                    <div class="list-row-title truncate">${escapeHtml(t.title)}</div>
                    <div class="list-row-sub">${escapeHtml(t.project_name)}${t.due_date ? ` · due ${escapeHtml(t.due_date)}` : ""}</div>
                  </div>
                  <span class="badge ${t.is_overdue ? "badge-error" : t.priority === "high" ? "badge-error" : t.priority === "medium" ? "badge-warning" : ""}">${t.is_overdue ? "overdue" : escapeHtml(t.priority)}</span>
                </div>
              `).join("")}
            </div>
          ` : `<div class="muted">No pending tasks.</div>`}
        </div>
      ` : ""}

      ${w.storage_summary !== false ? `
        <div class="card span-6" data-nav="/storage" style="cursor:pointer">
          <div class="card-header"><h2 class="card-title">${icon("hardDrive", 15)}Storage Intelligence</h2><span class="badge">Read-only</span></div>
          <div class="secondary" style="font-size:13px">${storage.artifact_count ? `${formatBytes(storage.total_bytes)} across ${storage.artifact_count} scanned artifact director${storage.artifact_count === 1 ? "y" : "ies"}` : "No storage scan run yet. Click to inspect development artifacts."}</div>
        </div>
      ` : ""}

      ${w.system_health !== false ? `
        <div class="card span-6" data-nav="/system" style="cursor:pointer">
          <div class="card-header"><h2 class="card-title">${icon("cpu", 15)}System Monitor</h2><span class="badge badge-success">Local</span></div>
          <div class="secondary" style="font-size:13px">Inspect live CPU, RAM, disk, battery, uptime, and optional NVIDIA GPU metrics.</div>
        </div>
      ` : ""}
    </section>
  `;

  root.querySelectorAll("[data-nav]").forEach((el) => el.addEventListener("click", () => navigate(el.getAttribute("data-nav"))));
  root.querySelector("#heroDiscoverBtn")?.addEventListener("click", () => hooks.discoverProjects?.());
}
