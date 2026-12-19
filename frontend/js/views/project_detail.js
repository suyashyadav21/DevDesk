/**
 * Project Detail Workspace (DevDesk v2.0)
 * Tabs: Overview, Intelligence & Memory, Git, Milestones, Tasks, Notes, Commands, Sessions
 */

import { api } from "../api.js";
import { icon, langColor } from "../icons.js";
import { deterministicColor, navigate, state } from "../state.js";
import { copyText, escapeHtml, formatCompactDuration, formatRelativeTime, formatShortDate, toast } from "../ui.js";

export async function renderProjectDetail(root, projectId, hooks) {
  const pid = Number(projectId);
  if (!pid) { navigate("/projects"); return; }

  let payload;
  try {
    payload = await api.get(`/api/projects/${pid}`);
    await api.post(`/api/projects/${pid}/open`, {});
  } catch (err) {
    root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>${escapeHtml(err.message)}</span></div>`;
    return;
  }

  const project = payload.project;
  let tasks = payload.tasks || [];
  let commands = payload.commands || [];
  let milestones = payload.milestones || [];
  let sessions = payload.sessions || [];
  const intel = payload.intelligence || {};
  const git = project.git || {};

  const idx = state.projects.findIndex((p) => p.id === pid);
  if (idx >= 0) state.projects[idx] = { ...state.projects[idx], ...project };
  hooks.setBreadcrumbs?.([{ label: "Projects", href: "#/projects" }, { label: project.name }]);

  let activeTab = state.activeProjectTab || "overview";

  const draw = () => {
    const pendingTasks = tasks.filter((t) => t.status === "pending");
    root.innerHTML = `
      <div class="card" style="margin-bottom:14px;padding:16px 18px;border-top:2px solid ${project.color || deterministicColor(project.name)}">
        <div class="page-header" style="margin-bottom:12px">
          <div style="display:flex;align-items:flex-start;gap:12px">
            <span class="proj-avatar" style="width:38px;height:38px;font-size:16px;background:${project.color || deterministicColor(project.name)}">${escapeHtml(project.name.slice(0, 1).toUpperCase())}</span>
            <div>
              <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
                <h1 class="page-title" style="margin:0">${escapeHtml(project.name)}</h1>
                <span class="badge" style="text-transform:capitalize">${escapeHtml((project.status || "active").replace("_", " "))}</span>
                ${!project.exists
                  ? `<span class="badge badge-error">Missing Directory</span>`
                  : git.is_git
                    ? git.needs_attention
                      ? `<span class="badge badge-warning">Attention</span>`
                      : `<span class="badge badge-success">Clean</span>`
                    : `<span class="badge">Local</span>`}
                ${git.is_git ? `<span class="badge mono">${icon("branch", 11)}${escapeHtml(git.branch || "HEAD")}</span>` : ""}
              </div>
              <p class="page-subtitle mono" style="font-size:11.5px;margin-top:3px">${escapeHtml(project.path)}</p>
            </div>
          </div>
          <div class="page-actions">
            <button class="btn btn-sm" type="button" id="pdExplorerBtn" ${!project.exists ? "disabled" : ""}>${icon("folderOpen", 13)}Explorer</button>
            <button class="btn btn-sm" type="button" id="pdPsBtn" ${!project.exists ? "disabled" : ""}>${icon("terminal", 13)}PowerShell</button>
            <button class="btn btn-sm" type="button" id="pdPortBtn" data-nav="/portfolio/${project.id}">${icon("briefcase", 13)}Portfolio</button>
            <button class="btn btn-sm btn-primary" type="button" data-nav="/ai-handoff/${project.id}">${icon("sparkles", 13)}AI Handoff</button>
          </div>
        </div>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px;padding-top:10px;border-top:1px solid var(--border-subtle)">
          <div><div class="muted" style="font-size:10.5px">Pending Tasks</div><strong style="font-size:15px">${pendingTasks.length}</strong></div>
          <div><div class="muted" style="font-size:10.5px">Milestones</div><strong style="font-size:15px">${milestones.length}</strong></div>
          <div><div class="muted" style="font-size:10.5px">Commands</div><strong style="font-size:15px">${commands.length}</strong></div>
          <div><div class="muted" style="font-size:10.5px">Focus Tracked</div><strong class="mono" style="font-size:14px">${formatCompactDuration(project.focus_seconds || 0)}</strong></div>
          <div><div class="muted" style="font-size:10.5px">Stack</div><div style="display:flex;gap:4px;flex-wrap:wrap;margin-top:2px">${(project.languages || []).slice(0, 3).map((l) => `<span class="badge" style="height:18px;font-size:10px"><span class="lang-dot" style="background:${langColor(l)}"></span>${escapeHtml(l)}</span>`).join("") || `<span class="muted" style="font-size:11px">—</span>`}</div></div>
        </div>
      </div>

      <div class="tabs" role="tablist">
        <button class="tab-btn ${activeTab === "overview" ? "active" : ""}" data-tab="overview">Overview</button>
        <button class="tab-btn ${activeTab === "intelligence" ? "active" : ""}" data-tab="intelligence">Intelligence &amp; Memory</button>
        <button class="tab-btn ${activeTab === "git" ? "active" : ""}" data-tab="git">Git</button>
        <button class="tab-btn ${activeTab === "milestones" ? "active" : ""}" data-tab="milestones">Milestones (${milestones.length})</button>
        <button class="tab-btn ${activeTab === "tasks" ? "active" : ""}" data-tab="tasks">Tasks (${pendingTasks.length})</button>
        <button class="tab-btn ${activeTab === "notes" ? "active" : ""}" data-tab="notes">Notes</button>
        <button class="tab-btn ${activeTab === "commands" ? "active" : ""}" data-tab="commands">Commands (${commands.length})</button>
        <button class="tab-btn ${activeTab === "sessions" ? "active" : ""}" data-tab="sessions">Sessions (${sessions.length})</button>
      </div>

      <div id="pdTabBody"></div>
    `;

    root.querySelectorAll("[data-nav]").forEach((el) => el.addEventListener("click", () => navigate(el.getAttribute("data-nav"))));
    root.querySelector("#pdExplorerBtn")?.addEventListener("click", () => api.post(`/api/projects/${pid}/action`, { action: "explorer" }).then(() => toast("Opened Explorer", "success")).catch((e) => toast(e.message, "error")));
    root.querySelector("#pdPsBtn")?.addEventListener("click", () => api.post(`/api/projects/${pid}/action`, { action: "powershell" }).then(() => toast("Opened PowerShell", "success")).catch((e) => toast(e.message, "error")));
    root.querySelectorAll("[data-tab]").forEach((btn) => btn.addEventListener("click", () => { activeTab = btn.getAttribute("data-tab"); state.activeProjectTab = activeTab; draw(); }));

    const body = root.querySelector("#pdTabBody");

    if (activeTab === "overview") {
      body.innerHTML = `
        <div class="bento-grid">
          <div class="card span-7">
            <div class="card-header"><h2 class="card-title">${icon("info", 15)}Metadata &amp; Next Step</h2></div>
            <form id="pdMetaForm" style="display:flex;flex-direction:column;gap:10px">
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
                <div class="field"><label class="field-label">Status</label>
                  <select id="pdStatus" class="select">
                    ${["planning", "active", "on_hold", "completed", "archived"].map((st) => `<option value="${st}" ${project.status === st ? "selected" : ""}>${st.replace("_", " ")}</option>`).join("")}
                  </select>
                </div>
                <div class="field"><label class="field-label">Priority</label>
                  <select id="pdPriority" class="select">
                    ${["high", "medium", "low"].map((pr) => `<option value="${pr}" ${project.priority === pr ? "selected" : ""}>${pr}</option>`).join("")}
                  </select>
                </div>
              </div>
              <div class="field"><label class="field-label">Description</label><input id="pdDesc" class="input" value="${escapeHtml(project.description || "")}" /></div>
              <div class="field"><label class="field-label">Tags (comma-separated)</label><input id="pdTags" class="input" value="${escapeHtml((project.tags || []).join(", "))}" placeholder="e.g., python, local-first, desktop" /></div>
              <div class="field"><label class="field-label">Immediate Next Step</label><input id="pdNextStep" class="input" value="${escapeHtml(project.next_step || "")}" /></div>
              <div style="display:flex;justify-content:flex-end"><button class="btn btn-primary" type="submit">${icon("check", 14)}Save Metadata</button></div>
            </form>
          </div>
          <div class="card span-5">
            <div class="card-header"><h2 class="card-title">${icon("barChart", 15)}Summary</h2></div>
            <div class="list-stack">
              <div class="list-row"><span class="secondary">Pending tasks</span><strong>${pendingTasks.length}</strong></div>
              <div class="list-row"><span class="secondary">Milestones</span><strong>${milestones.length}</strong></div>
              <div class="list-row"><span class="secondary">Focus tracked</span><span class="mono">${formatCompactDuration(project.focus_seconds || 0)}</span></div>
              <div class="list-row"><span class="secondary">Updated</span><span class="muted">${escapeHtml(formatShortDate(project.updated_at))}</span></div>
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:12px">
              ${(project.languages || []).map((l) => `<span class="badge"><span class="lang-dot" style="background:${langColor(l)}"></span>${escapeHtml(l)}</span>`).join("")}
              ${(project.frameworks || []).map((f) => `<span class="badge badge-accent">${escapeHtml(f)}</span>`).join("")}
            </div>
          </div>
        </div>
      `;
      body.querySelector("#pdMetaForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        const res = await api.patch(`/api/projects/${pid}`, {
          status: body.querySelector("#pdStatus").value,
          priority: body.querySelector("#pdPriority").value,
          description: body.querySelector("#pdDesc").value.trim(),
          tags: body.querySelector("#pdTags").value,
          next_step: body.querySelector("#pdNextStep").value.trim(),
        });
        Object.assign(project, res.project);
        toast("Project metadata saved", "success");
        draw();
      });
    }

    if (activeTab === "intelligence") {
      const checks = intel.checks || {};
      body.innerHTML = `
        <div class="bento-grid">
          <div class="card span-5">
            <div class="card-header"><h2 class="card-title">${icon("search", 15)}Detected Metadata</h2></div>
            <div class="list-stack" style="margin-bottom:10px">
              <div class="checklist-item"><span>Build systems</span><span class="mono">${escapeHtml((intel.build_systems || []).join(", ") || "None")}</span></div>
              <div class="checklist-item"><span>Package managers</span><span class="mono">${escapeHtml((intel.package_managers || []).join(", ") || "None")}</span></div>
              <div class="checklist-item"><span>README.md</span><span class="badge ${checks.readme ? "badge-success" : ""}">${checks.readme ? "Present" : "Missing"}</span></div>
              <div class="checklist-item"><span>LICENSE</span><span class="badge ${checks.license ? "badge-success" : ""}">${checks.license ? "Present" : "Missing"}</span></div>
              <div class="checklist-item"><span>Tests directory</span><span class="badge ${checks.tests_dir ? "badge-success" : ""}">${checks.tests_dir ? "Present" : "Missing"}</span></div>
              <div class="checklist-item"><span>AGENTS.md</span><span class="badge ${checks.agents_md ? "badge-success" : ""}">${checks.agents_md ? "Present" : "Missing"}</span></div>
            </div>
            <p class="field-hint" style="margin:0">${escapeHtml(intel.note || "")}</p>
          </div>

          <div class="card span-7">
            <div class="card-header"><h2 class="card-title">${icon("sparkles", 15)}Structured AI Project Memory</h2></div>
            <form id="pdMemForm" style="display:flex;flex-direction:column;gap:10px">
              <div class="field"><label class="field-label">Objective</label><textarea id="pmObj" class="textarea" style="min-height:54px">${escapeHtml(project.objective || "")}</textarea></div>
              <div class="field"><label class="field-label">Architecture Summary</label><textarea id="pmArch" class="textarea" style="min-height:60px">${escapeHtml(project.architecture_summary || "")}</textarea></div>
              <div class="field"><label class="field-label">Important Technical Decisions</label><textarea id="pmDec" class="textarea" style="min-height:54px">${escapeHtml(project.decisions || "")}</textarea></div>
              <div class="field"><label class="field-label">Known Bugs / Issues</label><textarea id="pmBugs" class="textarea" style="min-height:50px">${escapeHtml(project.known_bugs || "")}</textarea></div>
              <div class="field"><label class="field-label">Constraints</label><textarea id="pmConst" class="textarea" style="min-height:50px">${escapeHtml(project.constraints || "")}</textarea></div>
              <div class="field"><label class="field-label">Latest Verification Results</label><textarea id="pmVer" class="textarea" style="min-height:50px">${escapeHtml(project.verification_results || "")}</textarea></div>
              <div style="display:flex;justify-content:flex-end"><button class="btn btn-primary" type="submit">${icon("check", 14)}Save AI Memory</button></div>
            </form>
          </div>
        </div>
      `;
      body.querySelector("#pdMemForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        const res = await api.patch(`/api/projects/${pid}`, {
          objective: body.querySelector("#pmObj").value,
          architecture_summary: body.querySelector("#pmArch").value,
          decisions: body.querySelector("#pmDec").value,
          known_bugs: body.querySelector("#pmBugs").value,
          constraints: body.querySelector("#pmConst").value,
          verification_results: body.querySelector("#pmVer").value,
        });
        Object.assign(project, res.project);
        toast("Structured AI memory saved", "success");
      });
    }

    if (activeTab === "git") {
      body.innerHTML = !git.is_git
        ? `<div class="empty-state"><div class="empty-title">Not a Git repository</div></div>`
        : `
          <div class="bento-grid">
            <div class="card span-5">
              <div class="card-header"><h2 class="card-title">${icon("branch", 15)}Working Tree</h2></div>
              <div class="list-stack">
                <div class="list-row"><span class="secondary">Branch</span><span class="mono">${escapeHtml(git.branch)}</span></div>
                <div class="list-row"><span class="secondary">Local Branches</span><span class="mono">${escapeHtml((git.local_branches || []).join(", ") || git.branch)}</span></div>
                <div class="list-row"><span class="secondary">Ahead / Behind</span><span class="mono">+${git.ahead || 0} / -${git.behind || 0}</span></div>
                <div class="list-row"><span class="secondary">Staged / Unstaged / Untracked</span><span class="mono">${git.staged_count || 0} / ${git.unstaged_count || 0} / ${git.untracked_count || 0}</span></div>
              </div>
              ${git.remote_url ? `<button class="btn btn-sm" style="margin-top:10px" type="button" id="pdCopyRem">${icon("copy", 12)}Copy redacted remote URL</button>` : ""}
            </div>
            <div class="card span-7">
              <div class="card-header"><h2 class="card-title">${icon("commit", 15)}Recent Commits</h2></div>
              <div class="timeline">${(git.recent_commits || []).map((c) => `<div class="timeline-item"><span class="timeline-node"></span><div><div style="font-weight:500">${escapeHtml(c.subject)}</div><div class="muted" style="font-size:11px"><span class="mono">${escapeHtml(c.short_hash)}</span> · ${escapeHtml(c.author)}</div></div><span class="muted" style="font-size:11px">${escapeHtml(formatRelativeTime(c.date))}</span></div>`).join("") || `<div class="muted">No commits.</div>`}</div>
            </div>
          </div>
        `;
      body.querySelector("#pdCopyRem")?.addEventListener("click", () => copyText(git.remote_url, "Remote URL copied"));
    }

    if (activeTab === "milestones") {
      body.innerHTML = `
        <div class="card">
          <form id="msAddForm" style="display:flex;gap:8px;margin-bottom:14px;flex-wrap:wrap">
            <input id="msTitle" class="input" style="flex:1;min-width:200px" placeholder="New milestone title…" required />
            <input id="msDate" class="input" type="date" style="width:150px" />
            <button class="btn btn-primary" type="submit">${icon("plus", 14)}Add Milestone</button>
          </form>
          ${milestones.length ? `<div class="list-stack">${milestones.map((m) => `
            <div class="list-row" style="flex-direction:column;align-items:stretch;gap:6px">
              <div style="display:flex;align-items:center;justify-content:space-between;gap:8px">
                <div><strong>${escapeHtml(m.title)}</strong> <span class="badge">${escapeHtml(m.status)}</span> ${m.target_date ? `<span class="muted" style="font-size:11px">due ${escapeHtml(m.target_date)}</span>` : ""}</div>
                <div style="display:flex;align-items:center;gap:6px">
                  <span class="mono muted" style="font-size:12px">${m.completed_tasks}/${m.total_tasks} (${m.progress_pct}%)</span>
                  <button class="fav-btn" type="button" data-del-ms="${m.id}">${icon("trash", 13)}</button>
                </div>
              </div>
              <div class="progress-track"><div class="progress-fill ${m.progress_pct === 100 ? "success" : ""}" style="width:${m.progress_pct}%"></div></div>
            </div>
          `).join("")}</div>` : `<div class="muted">No milestones yet. Link tasks to milestones in the Tasks tab to track progress automatically.</div>`}
        </div>
      `;
      body.querySelector("#msAddForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        const res = await api.post("/api/milestones", { project_id: pid, title: body.querySelector("#msTitle").value.trim(), target_date: body.querySelector("#msDate").value || null });
        milestones.push(res.milestone);
        toast("Milestone created", "success");
        draw();
      });
      body.querySelectorAll("[data-del-ms]").forEach((btn) => btn.addEventListener("click", async () => {
        const id = Number(btn.getAttribute("data-del-ms"));
        await api.delete(`/api/milestones/${id}`);
        milestones = milestones.filter((m) => m.id !== id);
        draw();
      }));
    }

    if (activeTab === "tasks") {
      body.innerHTML = `
        <div class="card">
          <form id="pdTaskForm" style="display:flex;gap:8px;margin-bottom:14px;flex-wrap:wrap">
            <input id="pdTaskTitle" class="input" style="flex:1;min-width:200px" placeholder="Add a new task…" required />
            <select id="pdTaskPrio" class="select" style="width:110px"><option value="high">High</option><option value="medium" selected>Medium</option><option value="low">Low</option></select>
            <input id="pdTaskDue" class="input" type="date" style="width:145px" />
            <select id="pdTaskMs" class="select" style="width:160px"><option value="">No milestone</option>${milestones.map((m) => `<option value="${m.id}">${escapeHtml(m.title)}</option>`).join("")}</select>
            <button class="btn btn-primary" type="submit">${icon("plus", 14)}Add</button>
          </form>
          ${tasks.length ? `<div class="list-stack">${tasks.map((t) => `
            <div class="task-row ${t.status === "completed" ? "done" : ""}">
              <label class="check-label"><input type="checkbox" data-toggle-task="${t.id}" ${t.status === "completed" ? "checked" : ""} /></label>
              <div style="flex:1;min-width:0">
                <div class="task-title">${escapeHtml(t.title)}</div>
                <div class="muted" style="font-size:11px">${t.milestone_title ? `Milestone: ${escapeHtml(t.milestone_title)} · ` : ""}${t.due_date ? `Due ${escapeHtml(t.due_date)}` : ""}</div>
              </div>
              <span class="badge ${t.is_overdue ? "badge-error" : t.priority === "high" ? "badge-error" : t.priority === "medium" ? "badge-warning" : ""}">${t.is_overdue ? "overdue" : escapeHtml(t.priority)}</span>
              <button class="fav-btn" type="button" data-del-task="${t.id}">${icon("trash", 13)}</button>
            </div>
          `).join("")}</div>` : `<div class="muted">No tasks yet.</div>`}
        </div>
      `;
      body.querySelector("#pdTaskForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        const res = await api.post("/api/tasks", {
          project_id: pid,
          title: body.querySelector("#pdTaskTitle").value.trim(),
          priority: body.querySelector("#pdTaskPrio").value,
          due_date: body.querySelector("#pdTaskDue").value || null,
          milestone_id: body.querySelector("#pdTaskMs").value || null,
        });
        tasks.unshift(res.task);
        state.tasks.unshift(res.task);
        hooks.updateSidebarBadges?.();
        draw();
      });
      body.querySelectorAll("[data-toggle-task]").forEach((cb) => cb.addEventListener("change", async () => {
        const tid = Number(cb.getAttribute("data-toggle-task"));
        const res = await api.patch(`/api/tasks/${tid}`, { status: cb.checked ? "completed" : "pending" });
        tasks = tasks.map((t) => (t.id === tid ? res.task : t));
        state.tasks = state.tasks.map((t) => (t.id === tid ? res.task : t));
        const msRes = await api.get(`/api/milestones?project_id=${pid}`);
        milestones = msRes.milestones || milestones;
        hooks.updateSidebarBadges?.();
        draw();
      }));
      body.querySelectorAll("[data-del-task]").forEach((btn) => btn.addEventListener("click", async () => {
        const tid = Number(btn.getAttribute("data-del-task"));
        await api.delete(`/api/tasks/${tid}`);
        tasks = tasks.filter((t) => t.id !== tid);
        state.tasks = state.tasks.filter((t) => t.id !== tid);
        draw();
      }));
    }

    if (activeTab === "notes") {
      body.innerHTML = `
        <div class="card">
          <div class="card-header"><h2 class="card-title">${icon("fileText", 15)}Project Notes</h2></div>
          <textarea id="pdNotesArea" class="textarea mono" style="min-height:260px;font-size:12.5px">${escapeHtml(project.notes || "")}</textarea>
          <div style="display:flex;justify-content:flex-end;margin-top:10px"><button class="btn btn-primary" type="button" id="pdSaveNotesBtn">${icon("check", 14)}Save Notes</button></div>
        </div>
      `;
      body.querySelector("#pdSaveNotesBtn").addEventListener("click", async () => {
        const res = await api.patch(`/api/projects/${pid}`, { notes: body.querySelector("#pdNotesArea").value });
        project.notes = res.project.notes;
        toast("Notes saved", "success");
      });
    }

    if (activeTab === "commands") {
      body.innerHTML = `
        <div class="card">
          ${commands.length ? `<div class="list-stack">${commands.map((c) => `<div class="command-card"><div style="display:flex;justify-content:space-between"><strong>${escapeHtml(c.name)}</strong><button class="btn btn-sm" type="button" data-copy-cmd="${escapeHtml(c.command)}">${icon("copy", 12)}Copy</button></div><div class="code-block">${escapeHtml(c.command)}</div></div>`).join("")}</div>` : `<div class="muted">No project-specific commands yet. Add one in Command Vault.</div>`}
        </div>
      `;
      body.querySelectorAll("[data-copy-cmd]").forEach((btn) => btn.addEventListener("click", () => copyText(btn.getAttribute("data-copy-cmd"), "Copied")));
    }

    if (activeTab === "sessions") {
      body.innerHTML = `
        <div class="card">
          <div class="card-header"><h2 class="card-title">${icon("clock", 15)}Work Sessions</h2><button class="btn btn-sm btn-primary" type="button" data-nav="/focus">Open Focus Mode</button></div>
          ${sessions.length ? `<div class="list-stack">${sessions.map((s) => `<div class="list-row"><div><strong>${escapeHtml(s.objective || "Work session")}</strong><div class="muted" style="font-size:11px">${escapeHtml(formatRelativeTime(s.started_at))} · ${escapeHtml(s.mode)}</div></div><span class="mono">${formatCompactDuration(s.elapsed_sec)}</span></div>`).join("")}</div>` : `<div class="muted">No focus sessions recorded for this project yet.</div>`}
        </div>
      `;
      body.querySelectorAll("[data-nav]").forEach((el) => el.addEventListener("click", () => navigate(el.getAttribute("data-nav"))));
    }
  };

  draw();
}
