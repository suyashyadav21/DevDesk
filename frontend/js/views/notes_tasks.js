/**
 * Unified Notes and Tasks view across all projects.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { navigate, state } from "../state.js";
import { escapeHtml, formatRelativeTime, toast } from "../ui.js";

const taskFilters = { status: "all", priority: "", projectId: "" };

export async function renderNotesTasks(root, hooks) {
  let activeMode = "tasks";

  const draw = () => {
    const filteredTasks = state.tasks.filter((t) => {
      if (taskFilters.status !== "all" && t.status !== taskFilters.status) return false;
      if (taskFilters.priority && t.priority !== taskFilters.priority) return false;
      if (taskFilters.projectId && String(t.project_id) !== taskFilters.projectId) return false;
      return true;
    });

    const pendingCount = state.tasks.filter((t) => t.status === "pending").length;
    const completedCount = state.tasks.filter((t) => t.status === "completed").length;

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Notes and Tasks</h1>
          <p class="page-subtitle">${pendingCount} pending · ${completedCount} completed across ${state.projects.length} project(s)</p>
        </div>
        <div class="segmented">
          <button class="seg-btn ${activeMode === "tasks" ? "active" : ""}" type="button" data-mode="tasks">Tasks</button>
          <button class="seg-btn ${activeMode === "notes" ? "active" : ""}" type="button" data-mode="notes">Project Notes</button>
        </div>
      </div>

      ${activeMode === "tasks" ? `
        <div class="card" style="margin-bottom:16px">
          <form id="globalTaskForm" style="display:flex;gap:8px;flex-wrap:wrap">
            <select id="gtProject" class="select" style="width:190px" required ${!state.projects.length ? "disabled" : ""}>
              <option value="">Select project…</option>
              ${state.projects.map((p) => `<option value="${p.id}">${escapeHtml(p.name)}</option>`).join("")}
            </select>
            <input id="gtTitle" class="input" style="flex:1;min-width:220px" placeholder="Add a task for a project…" required ${!state.projects.length ? "disabled" : ""} />
            <select id="gtPrio" class="select" style="width:120px" ${!state.projects.length ? "disabled" : ""}>
              <option value="high">High</option>
              <option value="medium" selected>Medium</option>
              <option value="low">Low</option>
            </select>
            <button class="btn btn-primary" type="submit" ${!state.projects.length ? "disabled" : ""}>${icon("plus", 14)}Add Task</button>
          </form>
        </div>

        <div class="toolbar">
          <div class="toolbar-group">
            <select id="tfStatus" class="select" style="width:130px">
              <option value="all" ${taskFilters.status === "all" ? "selected" : ""}>All status</option>
              <option value="pending" ${taskFilters.status === "pending" ? "selected" : ""}>Pending</option>
              <option value="completed" ${taskFilters.status === "completed" ? "selected" : ""}>Completed</option>
            </select>
            <select id="tfPrio" class="select" style="width:130px">
              <option value="">All priorities</option>
              <option value="high" ${taskFilters.priority === "high" ? "selected" : ""}>High</option>
              <option value="medium" ${taskFilters.priority === "medium" ? "selected" : ""}>Medium</option>
              <option value="low" ${taskFilters.priority === "low" ? "selected" : ""}>Low</option>
            </select>
            <select id="tfProj" class="select" style="width:170px">
              <option value="">All projects</option>
              ${state.projects.map((p) => `<option value="${p.id}" ${taskFilters.projectId === String(p.id) ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}
            </select>
          </div>
        </div>

        <div class="list-stack">
          ${filteredTasks.length ? filteredTasks.map((t) => `
            <div class="task-row ${t.status === "completed" ? "done" : ""}">
              <label class="check-label" style="margin-top:2px">
                <input type="checkbox" data-toggle="${t.id}" ${t.status === "completed" ? "checked" : ""} />
              </label>
              <div style="flex:1;min-width:0">
                <div class="task-title">${escapeHtml(t.title)}</div>
                <div class="muted" style="font-size:11px;margin-top:2px">
                  <button class="crumb-link" type="button" data-nav="/project/${t.project_id}">${escapeHtml(t.project_name)}</button>
                  · updated ${escapeHtml(formatRelativeTime(t.updated_at))}
                </div>
              </div>
              <span class="badge ${t.priority === "high" ? "badge-error" : t.priority === "medium" ? "badge-warning" : ""}">${escapeHtml(t.priority)}</span>
              <button class="fav-btn" type="button" data-del="${t.id}" title="Delete">${icon("trash", 13)}</button>
            </div>
          `).join("") : `
            <div class="empty-state">
              <div class="empty-icon">${icon("tasks", 20)}</div>
              <div class="empty-title">No tasks match your filters</div>
              <div class="empty-desc">${state.projects.length ? "Create a task above to stay organized." : "Discover or add a project first to attach tasks."}</div>
            </div>
          `}
        </div>
      ` : `
        <div class="projects-grid">
          ${state.projects.length ? state.projects.map((p) => `
            <div class="card" style="display:flex;flex-direction:column;gap:10px">
              <div style="display:flex;align-items:center;justify-content:space-between">
                <strong style="font-size:14px">${escapeHtml(p.name)}</strong>
                <span class="muted" style="font-size:11px">${escapeHtml(formatRelativeTime(p.updated_at))}</span>
              </div>
              <textarea class="textarea mono" style="min-height:110px;font-size:12px" data-note-pid="${p.id}" placeholder="Add Markdown-compatible notes for ${escapeHtml(p.name)}…">${escapeHtml(p.notes || "")}</textarea>
              <div style="display:flex;justify-content:space-between;align-items:center">
                <button class="btn btn-ghost btn-sm" type="button" data-nav="/project/${p.id}">Open project</button>
                <button class="btn btn-primary btn-sm" type="button" data-save-note="${p.id}">${icon("check", 12)}Save Note</button>
              </div>
            </div>
          `).join("") : `<div class="empty-state"><div class="empty-title">No projects yet</div></div>`}
        </div>
      `}
    `;

    root.querySelectorAll("[data-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeMode = btn.getAttribute("data-mode");
        draw();
      });
    });

    root.querySelectorAll("[data-nav]").forEach((el) => {
      el.addEventListener("click", () => navigate(el.getAttribute("data-nav")));
    });

    if (activeMode === "tasks") {
      root.querySelector("#globalTaskForm")?.addEventListener("submit", async (e) => {
        e.preventDefault();
        const project_id = Number(root.querySelector("#gtProject").value);
        const title = root.querySelector("#gtTitle").value.trim();
        const priority = root.querySelector("#gtPrio").value;
        if (!project_id || !title) return;
        const res = await api.post("/api/tasks", { project_id, title, priority });
        state.tasks.unshift(res.task);
        hooks.updateSidebarBadges?.();
        toast("Task added", "success");
        draw();
      });

      root.querySelector("#tfStatus")?.addEventListener("change", (e) => { taskFilters.status = e.target.value; draw(); });
      root.querySelector("#tfPrio")?.addEventListener("change", (e) => { taskFilters.priority = e.target.value; draw(); });
      root.querySelector("#tfProj")?.addEventListener("change", (e) => { taskFilters.projectId = e.target.value; draw(); });

      root.querySelectorAll("[data-toggle]").forEach((cb) => {
        cb.addEventListener("change", async () => {
          const tid = Number(cb.getAttribute("data-toggle"));
          const res = await api.patch(`/api/tasks/${tid}`, { status: cb.checked ? "completed" : "pending" });
          state.tasks = state.tasks.map((t) => (t.id === tid ? res.task : t));
          hooks.updateSidebarBadges?.();
          draw();
        });
      });

      root.querySelectorAll("[data-del]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const tid = Number(btn.getAttribute("data-del"));
          await api.delete(`/api/tasks/${tid}`);
          state.tasks = state.tasks.filter((t) => t.id !== tid);
          hooks.updateSidebarBadges?.();
          draw();
        });
      });
    } else {
      root.querySelectorAll("[data-save-note]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const pid = Number(btn.getAttribute("data-save-note"));
          const textarea = root.querySelector(`[data-note-pid="${pid}"]`);
          const res = await api.patch(`/api/projects/${pid}`, { notes: textarea.value });
          const p = state.projects.find((x) => x.id === pid);
          if (p) Object.assign(p, res.project);
          toast(`Saved notes for ${p?.name || "project"}`, "success");
        });
      });
    }
  };

  draw();
}
