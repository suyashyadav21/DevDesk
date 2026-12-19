/**
 * Unified Tasks, Kanban Board, Milestone Roadmap & Project Notes (DevDesk v3.1).
 * Accessible status controls work without drag-and-drop; drag-and-drop is optional.
 */

import { api } from "../api.js";
import { clearDraft, loadDraft, saveDraft } from "../drafts.js";
import { icon } from "../icons.js";
import { navigate, state } from "../state.js";
import { escapeHtml, formatRelativeTime, toast } from "../ui.js";

const BOARD_COLS = [
  { id: "backlog", label: "Backlog", color: "var(--text-muted)" },
  { id: "todo", label: "To Do", color: "var(--info)" },
  { id: "in_progress", label: "In Progress", color: "var(--accent)" },
  { id: "review", label: "Review", color: "var(--warning)" },
  { id: "completed", label: "Completed", color: "var(--success)" },
];

const taskFilters = { status: "all", priority: "", projectId: "", query: "" };

export async function renderNotesTasks(root, hooks) {
  let activeMode = localStorage.getItem("devdesk_tasks_mode") || "kanban";

  const moveTask = async (tid, boardStatus) => {
    try {
      const res = await api.patch(`/api/tasks/${tid}`, { board_status: boardStatus });
      state.tasks = state.tasks.map((t) => (t.id === tid ? res.task : t));
      hooks.updateSidebarBadges?.();
      toast(`Moved to ${BOARD_COLS.find((c) => c.id === boardStatus)?.label || boardStatus}`, "success");
      draw();
    } catch (err) {
      toast(err.message, "error");
    }
  };

  const draw = async () => {
    let milestones = state.milestones || [];
    if (activeMode === "roadmap") {
      try {
        const res = await api.get("/api/milestones");
        milestones = res.milestones || [];
        state.milestones = milestones;
      } catch { /* keep cached */ }
    }

    const q = taskFilters.query.trim().toLowerCase();
    const filteredTasks = state.tasks.filter((t) => {
      if (taskFilters.status !== "all" && t.status !== taskFilters.status) return false;
      if (taskFilters.priority && t.priority !== taskFilters.priority) return false;
      if (taskFilters.projectId && String(t.project_id) !== taskFilters.projectId) return false;
      if (q && !`${t.title} ${t.project_name || ""} ${t.description || ""}`.toLowerCase().includes(q)) return false;
      return true;
    });

    const pendingCount = state.tasks.filter((t) => t.status === "pending").length;
    const completedCount = state.tasks.filter((t) => t.status === "completed").length;

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Tasks, Kanban &amp; Roadmap</h1>
          <p class="page-subtitle">${pendingCount} pending · ${completedCount} completed across ${state.projects.length} project(s)</p>
        </div>
        <div class="segmented" role="tablist">
          <button class="seg-btn ${activeMode === "kanban" ? "active" : ""}" type="button" data-mode="kanban">Kanban</button>
          <button class="seg-btn ${activeMode === "tasks" ? "active" : ""}" type="button" data-mode="tasks">List</button>
          <button class="seg-btn ${activeMode === "roadmap" ? "active" : ""}" type="button" data-mode="roadmap">Roadmap</button>
          <button class="seg-btn ${activeMode === "notes" ? "active" : ""}" type="button" data-mode="notes">Project Notes</button>
        </div>
      </div>

      ${(activeMode === "kanban" || activeMode === "tasks") ? `
        <div class="card" style="margin-bottom:12px">
          <form id="globalTaskForm" style="display:flex;gap:8px;flex-wrap:wrap">
            <select id="gtProject" class="select" style="width:180px" required ${!state.projects.length ? "disabled" : ""}>
              <option value="">Select project…</option>
              ${state.projects.map((p) => `<option value="${p.id}">${escapeHtml(p.name)}</option>`).join("")}
            </select>
            <input id="gtTitle" class="input" style="flex:1;min-width:200px" placeholder="Add a new task…" required ${!state.projects.length ? "disabled" : ""} />
            <select id="gtPrio" class="select" style="width:110px" ${!state.projects.length ? "disabled" : ""}>
              <option value="high">High</option><option value="medium" selected>Medium</option><option value="low">Low</option>
            </select>
            <input id="gtDue" class="input" type="date" style="width:140px" ${!state.projects.length ? "disabled" : ""} />
            <button class="btn btn-primary" type="submit" ${!state.projects.length ? "disabled" : ""}>${icon("plus", 14)}Add</button>
          </form>
        </div>

        <div class="toolbar" style="margin-bottom:12px">
          <div class="toolbar-group">
            <div class="search-wrap" style="width:220px">${icon("search", 14)}<input id="tfQuery" class="input" type="search" placeholder="Filter tasks…" value="${escapeHtml(taskFilters.query)}" /></div>
            <select id="tfPrio" class="select" style="width:125px"><option value="">All priorities</option><option value="high" ${taskFilters.priority === "high" ? "selected" : ""}>High</option><option value="medium" ${taskFilters.priority === "medium" ? "selected" : ""}>Medium</option><option value="low" ${taskFilters.priority === "low" ? "selected" : ""}>Low</option></select>
            <select id="tfProj" class="select" style="width:160px"><option value="">All projects</option>${state.projects.map((p) => `<option value="${p.id}" ${taskFilters.projectId === String(p.id) ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}</select>
          </div>
        </div>
      ` : ""}

      ${activeMode === "kanban" ? `
        <div class="kanban-grid" style="grid-template-columns:repeat(5,minmax(195px,1fr));overflow-x:auto;padding-bottom:6px">
          ${BOARD_COLS.map((col) => {
            const colTasks = filteredTasks.filter((t) => (t.board_status || (t.status === "completed" ? "completed" : "todo")) === col.id);
            return `
              <div class="kanban-col" data-kcol="${col.id}">
                <div class="kanban-col-head"><span><span class="kanban-dot" style="background:${col.color}"></span>${escapeHtml(col.label)}</span><span class="badge">${colTasks.length}</span></div>
                ${colTasks.map((t) => `
                  <article class="card" draggable="true" data-ktask="${t.id}" style="padding:10px;display:flex;flex-direction:column;gap:6px;cursor:grab">
                    <div style="font-size:12.5px;font-weight:500;${col.id === "completed" ? "text-decoration:line-through;color:var(--text-muted)" : ""}">${escapeHtml(t.title)}</div>
                    <div class="muted" style="font-size:10.5px;display:flex;gap:5px;flex-wrap:wrap;align-items:center">
                      <span class="badge" style="height:17px;font-size:10px">${escapeHtml(t.project_name)}</span>
                      <span class="badge ${t.is_overdue ? "badge-error" : t.priority === "high" ? "badge-error" : t.priority === "medium" ? "badge-warning" : ""}" style="height:17px;font-size:10px">${t.is_overdue ? "overdue" : escapeHtml(t.priority)}</span>
                      ${t.due_date ? `<span>${escapeHtml(t.due_date)}</span>` : ""}
                    </div>
                    <div style="display:flex;align-items:center;justify-content:space-between;gap:4px;margin-top:2px">
                      <select class="select" style="height:24px;font-size:10.5px;padding:0 4px" data-kmove="${t.id}" aria-label="Move task ${escapeHtml(t.title)}">
                        ${BOARD_COLS.map((opt) => `<option value="${opt.id}" ${col.id === opt.id ? "selected" : ""}>${escapeHtml(opt.label)}</option>`).join("")}
                      </select>
                      <button class="fav-btn" style="width:22px;height:22px" type="button" data-del="${t.id}" title="Delete">${icon("trash", 12)}</button>
                    </div>
                  </article>
                `).join("") || `<div class="muted" style="font-size:11px;padding:8px 2px">Empty</div>`}
              </div>
            `;
          }).join("")}
        </div>
      ` : ""}

      ${activeMode === "tasks" ? `
        <div class="list-stack">
          ${filteredTasks.length ? filteredTasks.map((t) => `
            <div class="task-row ${t.status === "completed" ? "done" : ""}">
              <label class="check-label" style="margin-top:2px"><input type="checkbox" data-toggle="${t.id}" ${t.status === "completed" ? "checked" : ""} /></label>
              <div style="flex:1;min-width:0">
                <div class="task-title">${escapeHtml(t.title)}</div>
                <div class="muted" style="font-size:11px;margin-top:2px">
                  <button class="crumb-link" type="button" data-nav="/project/${t.project_id}">${escapeHtml(t.project_name)}</button>
                  · ${escapeHtml((t.board_status || "todo").replace("_", " "))}
                  ${t.due_date ? ` · due ${escapeHtml(t.due_date)}` : ""}
                </div>
              </div>
              <span class="badge ${t.is_overdue ? "badge-error" : t.priority === "high" ? "badge-error" : t.priority === "medium" ? "badge-warning" : ""}">${t.is_overdue ? "overdue" : escapeHtml(t.priority)}</span>
              <button class="fav-btn" type="button" data-del="${t.id}" title="Delete">${icon("trash", 13)}</button>
            </div>
          `).join("") : `<div class="empty-state"><div class="empty-title">No matching tasks</div></div>`}
        </div>
      ` : ""}

      ${activeMode === "roadmap" ? `
        <div class="card">
          <div class="card-header"><h2 class="card-title">${icon("flag", 15)}Milestone Roadmap</h2><span class="badge">${milestones.length} milestone(s)</span></div>
          ${milestones.length ? `
            <div class="list-stack">
              ${milestones.map((m) => `
                <div class="list-row" style="flex-direction:column;align-items:stretch;gap:6px;cursor:pointer" data-nav="/project/${m.project_id}">
                  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
                    <div>
                      <strong>${escapeHtml(m.title)}</strong>
                      <span class="badge badge-accent" style="margin-left:6px">${escapeHtml(m.project_name)}</span>
                      <span class="badge" style="margin-left:4px">${escapeHtml(m.status)}</span>
                    </div>
                    <div class="muted" style="font-size:11px">
                      ${m.target_date ? `Target: ${escapeHtml(m.target_date)}` : "No target date"} · ${m.completed_tasks}/${m.total_tasks} tasks (${m.progress_pct}%)
                    </div>
                  </div>
                  <div class="progress-track"><div class="progress-fill ${m.progress_pct === 100 ? "success" : ""}" style="width:${m.progress_pct}%"></div></div>
                </div>
              `).join("")}
            </div>
          ` : `<div class="empty-state" style="padding:24px"><div class="empty-title">No milestones yet</div><div class="empty-desc">Create milestones inside any project detail view to populate the roadmap.</div></div>`}
        </div>
      ` : ""}

      ${activeMode === "notes" ? `
        <div class="projects-grid">
          ${state.projects.length ? state.projects.map((p) => `
            <div class="card" style="display:flex;flex-direction:column;gap:10px">
              <div style="display:flex;align-items:center;justify-content:space-between">
                <strong style="font-size:14px">${escapeHtml(p.name)}</strong>
                <span class="muted" style="font-size:11px">${escapeHtml(formatRelativeTime(p.updated_at))}</span>
              </div>
              <textarea class="textarea mono" style="min-height:110px;font-size:12px" data-note-pid="${p.id}" placeholder="Markdown notes…">${escapeHtml(p.notes || "")}</textarea>
              <div style="display:flex;justify-content:space-between">
                <button class="btn btn-ghost btn-sm" type="button" data-nav="/project/${p.id}">Open project</button>
                <button class="btn btn-primary btn-sm" type="button" data-save-note="${p.id}">${icon("check", 12)}Save</button>
              </div>
            </div>
          `).join("") : `<div class="empty-state"><div class="empty-title">No projects yet</div></div>`}
        </div>
      ` : ""}
    `;

    root.querySelectorAll("[data-mode]").forEach((btn) => btn.addEventListener("click", () => {
      activeMode = btn.getAttribute("data-mode");
      localStorage.setItem("devdesk_tasks_mode", activeMode);
      draw();
    }));
    root.querySelectorAll("[data-nav]").forEach((el) => el.addEventListener("click", () => navigate(el.getAttribute("data-nav"))));

    root.querySelector("#globalTaskForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const project_id = Number(root.querySelector("#gtProject").value);
      const title = root.querySelector("#gtTitle").value.trim();
      if (!project_id || !title) return;
      const res = await api.post("/api/tasks", {
        project_id, title, priority: root.querySelector("#gtPrio").value, due_date: root.querySelector("#gtDue").value || null,
      });
      state.tasks.unshift(res.task);
      hooks.updateSidebarBadges?.();
      toast("Task added", "success");
      draw();
    });

    root.querySelector("#tfQuery")?.addEventListener("input", (e) => { taskFilters.query = e.target.value; draw(); });
    root.querySelector("#tfPrio")?.addEventListener("change", (e) => { taskFilters.priority = e.target.value; draw(); });
    root.querySelector("#tfProj")?.addEventListener("change", (e) => { taskFilters.projectId = e.target.value; draw(); });

    root.querySelectorAll("[data-kmove]").forEach((sel) => sel.addEventListener("change", () => moveTask(Number(sel.getAttribute("data-kmove")), sel.value)));

    // Optional drag-and-drop support
    root.querySelectorAll("[data-ktask]").forEach((card) => {
      card.addEventListener("dragstart", (e) => e.dataTransfer?.setData("text/plain", card.getAttribute("data-ktask")));
    });
    root.querySelectorAll("[data-kcol]").forEach((col) => {
      col.addEventListener("dragover", (e) => { e.preventDefault(); col.classList.add("drag-over"); });
      col.addEventListener("dragleave", () => col.classList.remove("drag-over"));
      col.addEventListener("drop", (e) => {
        e.preventDefault();
        col.classList.remove("drag-over");
        const tid = Number(e.dataTransfer?.getData("text/plain"));
        if (tid) moveTask(tid, col.getAttribute("data-kcol"));
      });
    });

    root.querySelectorAll("[data-toggle]").forEach((cb) => cb.addEventListener("change", async () => {
      const tid = Number(cb.getAttribute("data-toggle"));
      await moveTask(tid, cb.checked ? "completed" : "todo");
    }));
    root.querySelectorAll("[data-del]").forEach((btn) => btn.addEventListener("click", async () => {
      const tid = Number(btn.getAttribute("data-del"));
      await api.delete(`/api/tasks/${tid}`);
      state.tasks = state.tasks.filter((t) => t.id !== tid);
      hooks.updateSidebarBadges?.();
      draw();
    }));
    root.querySelectorAll("[data-note-pid]").forEach((ta) => {
      const pid = Number(ta.getAttribute("data-note-pid"));
      const nKey = `note:${pid}`;
      let nTimer = null;
      const rec = loadDraft(nKey);
      if (rec?.value && rec.value !== ta.value) {
        const bar = document.createElement("div");
        bar.className = "notice warning";
        bar.style.cssText = "margin-bottom:6px;display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:11.5px";
        bar.innerHTML = `<span>Recovered unsaved note draft</span><span style="display:flex;gap:6px"><button class="btn btn-sm btn-primary" type="button" data-nr>Restore</button><button class="btn btn-sm" type="button" data-nd>Discard</button></span>`;
        ta.parentElement?.insertBefore(bar, ta);
        bar.querySelector("[data-nr]").addEventListener("click", () => { ta.value = rec.value; bar.remove(); });
        bar.querySelector("[data-nd]").addEventListener("click", () => { clearDraft(nKey); bar.remove(); });
      }
      ta.addEventListener("input", () => { clearTimeout(nTimer); nTimer = setTimeout(() => saveDraft(nKey, ta.value), 400); });
    });
    root.querySelectorAll("[data-save-note]").forEach((btn) => btn.addEventListener("click", async () => {
      const pid = Number(btn.getAttribute("data-save-note"));
      const textarea = root.querySelector(`[data-note-pid="${pid}"]`);
      const res = await api.patch(`/api/projects/${pid}`, { notes: textarea.value });
      const p = state.projects.find((x) => x.id === pid);
      if (p) Object.assign(p, res.project);
      clearDraft(`note:${pid}`);
      toast("Notes saved", "success");
    }));
  };

  draw();
}
