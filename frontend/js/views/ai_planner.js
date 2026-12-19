/**
 * AI Development Session Planner (DevDesk v3.3.0)
 * Organizes multiple AI-assisted tasks inside manually specified quota & time budgets.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { navigate, state } from "../state.js";
import { closeModal, escapeHtml, openModal, toast } from "../ui.js";

export async function renderAiPlanner(root) {
  const draw = async () => {
    let data;
    try { data = await api.get("/api/ai-plans"); }
    catch (err) { root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>${escapeHtml(err.message)}</span></div>`; return; }
    const plans = data.plans || [];
    const profiles = data.profiles || [];

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">AI Session Planner</h1>
          <p class="page-subtitle">Plan multiple AI-assisted tasks within your manual quota &amp; time budget</p>
        </div>
        <div class="page-actions">
          <button class="btn btn-primary btn-sm" type="button" id="plNewBtn">${icon("plus", 13)}New Session Plan</button>
        </div>
      </div>

      <div class="notice" style="margin-bottom:14px">${icon("info", 15)}<span>All budgets and estimates are user-configured. Actual consumption is recorded manually after task completion.</span></div>

      ${plans.length ? `
        <div class="list-stack">
          ${plans.map((p) => {
            const pct = p.total_tasks ? Math.round((p.completed_tasks / p.total_tasks) * 100) : 0;
            return `
              <div class="card">
                <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;flex-wrap:wrap;margin-bottom:10px">
                  <div>
                    <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                      <strong style="font-size:15px">${escapeHtml(p.name)}</strong>
                      <span class="badge badge-accent">${escapeHtml(p.agent_id)}</span>
                      ${p.project_name ? `<span class="badge">${escapeHtml(p.project_name)}</span>` : ""}
                    </div>
                    <div class="muted" style="font-size:11.5px;margin-top:3px">
                      Budget: <strong>${p.remaining_quota} ${escapeHtml(p.quota_unit)}</strong> · ${p.time_budget_min}m &nbsp;|&nbsp;
                      Est. Remaining: <strong style="color:${p.remaining_quota_after_plan < 0 ? "var(--error)" : "var(--success)"}">${p.remaining_quota_after_plan} ${escapeHtml(p.quota_unit)}</strong> · ${p.remaining_time_min}m
                    </div>
                  </div>
                  <div style="display:flex;gap:6px">
                    <button class="btn btn-sm" type="button" data-pl-addt="${p.id}">${icon("plus", 12)}Add Task</button>
                    <button class="fav-btn" type="button" data-pl-del="${p.id}">${icon("trash", 13)}</button>
                  </div>
                </div>

                ${(p.warnings || []).map((w) => `<div class="notice warning" style="margin-bottom:8px;padding:6px 10px;font-size:12px">${icon("alert", 13)}<span>${escapeHtml(w)}</span></div>`).join("")}

                <div style="display:flex;justify-content:space-between;font-size:11px;margin-bottom:4px" class="muted">
                  <span>Progress: ${p.completed_tasks}/${p.total_tasks} tasks (${pct}%)</span>
                  <span>Actual used: ${p.actual_quota_used} ${escapeHtml(p.quota_unit)}</span>
                </div>
                <div class="progress-track" style="margin-bottom:10px"><div class="progress-fill ${pct === 100 ? "success" : ""}" style="width:${pct}%"></div></div>

                ${(p.tasks || []).length ? `
                  <div class="list-stack">
                    ${p.tasks.map((t) => `
                      <div class="list-row" style="padding:8px 10px">
                        <div class="list-row-main">
                          <div class="list-row-title" style="${t.status === "completed" ? "text-decoration:line-through;color:var(--text-muted)" : ""}">
                            <span>${escapeHtml(t.title)}</span>
                            <span class="badge ${t.priority === "high" ? "badge-error" : ""}" style="font-size:10px">${escapeHtml(t.priority)}</span>
                          </div>
                          <div class="list-row-sub">
                            Est: ${t.est_quota} ${escapeHtml(p.quota_unit)} · ${t.est_duration_min}m
                            ${t.actual_quota !== null ? ` &nbsp;|&nbsp; Actual: ${t.actual_quota} ${escapeHtml(p.quota_unit)}${t.actual_duration_min ? ` · ${t.actual_duration_min}m` : ""}` : ""}
                          </div>
                        </div>
                        <div style="display:flex;gap:4px;align-items:center">
                          ${t.status !== "completed" ? `<button class="btn btn-sm" type="button" data-pt-done="${t.id}" data-pt-unit="${escapeHtml(p.quota_unit)}">Complete</button>` : `<span class="badge badge-success">Done</span>`}
                          <button class="btn btn-ghost btn-sm" type="button" data-pt-wf="${t.id}" title="Open AI Workflow Center">${icon("sparkles", 12)}</button>
                          <button class="fav-btn" type="button" data-pt-del="${t.id}">${icon("trash", 12)}</button>
                        </div>
                      </div>
                    `).join("")}
                  </div>
                ` : `<div class="muted" style="font-size:12px">No planned tasks yet. Click "Add Task".</div>`}
              </div>
            `;
          }).join("")}
        </div>
      ` : `
        <div class="empty-state">
          <div class="empty-icon">${icon("flag", 20)}</div>
          <div class="empty-title">No session plans yet</div>
          <div class="empty-desc">Create a session plan to budget your remaining AI quota and time across ordered development objectives.</div>
        </div>
      `}
    `;

    root.querySelector("#plNewBtn").addEventListener("click", () => {
      openModal({
        title: "New AI Session Plan",
        bodyHtml: `
          <div class="field"><label class="field-label">Plan Name</label><input id="pnName" class="input" placeholder="e.g., Weekend Sprint" /></div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
            <div class="field"><label class="field-label">Agent</label><select id="pnAgent" class="select">${profiles.map((a) => `<option value="${escapeHtml(a.id)}">${escapeHtml(a.display_name)}</option>`).join("")}</select></div>
            <div class="field"><label class="field-label">Project</label><select id="pnProj" class="select"><option value="">None</option>${state.projects.map((p) => `<option value="${p.id}">${escapeHtml(p.name)}</option>`).join("")}</select></div>
          </div>
          <div style="display:grid;grid-template-columns:1fr 80px 1fr;gap:10px">
            <div class="field"><label class="field-label">Remaining Quota</label><input id="pnQuota" class="input" type="number" min="0" step="0.5" value="20" /></div>
            <div class="field"><label class="field-label">Unit</label><input id="pnUnit" class="input" value="%" /></div>
            <div class="field"><label class="field-label">Time Budget (min)</label><input id="pnTime" class="input" type="number" min="5" value="120" /></div>
          </div>
        `,
        footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="pnSave">Create Plan</button>`,
        onMount: (m) => m.querySelector("#pnSave").addEventListener("click", async () => {
          await api.post("/api/ai-plans", {
            name: m.querySelector("#pnName").value.trim() || "Session Plan",
            agent_id: m.querySelector("#pnAgent").value,
            project_id: m.querySelector("#pnProj").value || null,
            remaining_quota: Number(m.querySelector("#pnQuota").value) || 0,
            quota_unit: m.querySelector("#pnUnit").value.trim() || "%",
            time_budget_min: Number(m.querySelector("#pnTime").value) || 120,
          });
          closeModal(); toast("Session plan created", "success"); draw();
        }),
      });
    });

    root.querySelectorAll("[data-pl-addt]").forEach((btn) => btn.addEventListener("click", () => {
      const planId = Number(btn.getAttribute("data-pl-addt"));
      openModal({
        title: "Add Planned Task",
        bodyHtml: `
          <div class="field"><label class="field-label">Task Objective</label><input id="ptTitle" class="input" placeholder="e.g., Add OAuth refresh tests" /></div>
          <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px">
            <div class="field"><label class="field-label">Priority</label><select id="ptPrio" class="select"><option value="high">High</option><option value="medium" selected>Medium</option><option value="low">Low</option></select></div>
            <div class="field"><label class="field-label">Est. Quota</label><input id="ptQ" class="input" type="number" min="0" step="0.5" value="2" /></div>
            <div class="field"><label class="field-label">Est. Min</label><input id="ptD" class="input" type="number" min="1" value="20" /></div>
          </div>
        `,
        footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="ptSave">Add</button>`,
        onMount: (m) => m.querySelector("#ptSave").addEventListener("click", async () => {
          const title = m.querySelector("#ptTitle").value.trim();
          if (!title) return;
          await api.post(`/api/ai-plans/${planId}/tasks`, {
            title, priority: m.querySelector("#ptPrio").value,
            est_quota: Number(m.querySelector("#ptQ").value) || 0,
            est_duration_min: Number(m.querySelector("#ptD").value) || 15,
          });
          closeModal(); toast("Task added to plan", "success"); draw();
        }),
      });
    }));

    root.querySelectorAll("[data-pt-done]").forEach((btn) => btn.addEventListener("click", () => {
      const tid = Number(btn.getAttribute("data-pt-done"));
      const unit = btn.getAttribute("data-pt-unit") || "%";
      openModal({
        title: "Record Actual Completion Metrics",
        bodyHtml: `
          <div class="field"><label class="field-label">Actual Quota Observed (${escapeHtml(unit)}, optional)</label><input id="pcAQ" class="input" type="number" min="0" step="0.1" /></div>
          <div class="field"><label class="field-label">Actual Duration (min, optional)</label><input id="pcAD" class="input" type="number" min="0" /></div>
        `,
        footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="pcSave">Mark Completed</button>`,
        onMount: (m) => m.querySelector("#pcSave").addEventListener("click", async () => {
          await api.patch(`/api/ai-plan-tasks/${tid}`, {
            status: "completed",
            actual_quota: m.querySelector("#pcAQ").value || null,
            actual_duration_min: m.querySelector("#pcAD").value || null,
          });
          closeModal(); toast("Task marked completed", "success"); draw();
        }),
      });
    }));

    root.querySelectorAll("[data-pt-wf]").forEach((btn) => btn.addEventListener("click", () => navigate("/ai-workflows")));
    root.querySelectorAll("[data-pl-del]").forEach((btn) => btn.addEventListener("click", async () => { await api.delete(`/api/ai-plans/${btn.getAttribute("data-pl-del")}`); draw(); }));
    root.querySelectorAll("[data-pt-del]").forEach((btn) => btn.addEventListener("click", async () => { await api.delete(`/api/ai-plan-tasks/${btn.getAttribute("data-pt-del")}`); draw(); }));
  };

  draw();
}
