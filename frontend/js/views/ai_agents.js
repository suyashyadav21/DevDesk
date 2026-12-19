/**
 * AI Agent Management Center (DevDesk v3.0)
 * Configurable profiles (Antigravity, Hermes, ChatGPT, Claude, Codex, Gemini, custom)
 * + Manual user-controlled Agent Task Tracker.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { navigate, state } from "../state.js";
import { closeModal, escapeHtml, formatRelativeTime, openModal, toast } from "../ui.js";

const TASK_STATUSES = [
  { id: "planned", label: "Planned" },
  { id: "running", label: "Running" },
  { id: "awaiting_approval", label: "Awaiting Approval" },
  { id: "needs_review", label: "Needs Review" },
  { id: "completed", label: "Completed" },
  { id: "failed", label: "Failed" },
];

export async function renderAiAgents(root) {
  let activeTab = "profiles";
  let statusFilter = "all";

  const draw = async () => {
    let data;
    try { data = await api.get("/api/agents"); }
    catch (err) { root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>${escapeHtml(err.message)}</span></div>`; return; }
    const profiles = data.profiles || [];
    const tasks = (data.tasks || []).filter((t) => statusFilter === "all" || t.status === statusFilter);

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">AI Agents</h1>
          <p class="page-subtitle">Manage local agent profiles and explicitly track external agent tasks</p>
        </div>
        <div class="page-actions">
          <button class="btn btn-sm" type="button" data-nav="/ai-handoff">${icon("sparkles", 13)}Handoff Builder</button>
          <button class="btn btn-sm btn-primary" type="button" id="agNewTaskBtn">${icon("plus", 13)}New Agent Task</button>
        </div>
      </div>

      <div class="notice" style="margin-bottom:12px">${icon("info", 15)}<span>Statuses are 100% manually controlled. DevDesk never claims live visibility into external AI agents.</span></div>

      <div class="tabs">
        <button class="tab-btn ${activeTab === "profiles" ? "active" : ""}" data-atab="profiles">Profiles (${profiles.length})</button>
        <button class="tab-btn ${activeTab === "tasks" ? "active" : ""}" data-atab="tasks">Task Tracker (${data.tasks.length})</button>
      </div>

      <div id="agBody"></div>
    `;

    root.querySelectorAll("[data-nav]").forEach((el) => el.addEventListener("click", () => navigate(el.getAttribute("data-nav"))));
    root.querySelectorAll("[data-atab]").forEach((b) => b.addEventListener("click", () => { activeTab = b.getAttribute("data-atab"); draw(); }));

    root.querySelector("#agNewTaskBtn").addEventListener("click", () => {
      openModal({
        title: "New Manual Agent Task",
        bodyHtml: `
          <div class="field"><label class="field-label">Agent</label><select id="atAgent" class="select">${profiles.map((p) => `<option value="${escapeHtml(p.id)}">${escapeHtml(p.display_name)}</option>`).join("")}</select></div>
          <div class="field"><label class="field-label">Project</label><select id="atProj" class="select"><option value="">None</option>${state.projects.map((p) => `<option value="${p.id}">${escapeHtml(p.name)}</option>`).join("")}</select></div>
          <div class="field"><label class="field-label">Objective</label><input id="atObj" class="input" placeholder="e.g., Implement OAuth token refresh" required /></div>
          <div class="field"><label class="field-label">Initial Status</label><select id="atSt" class="select">${TASK_STATUSES.map((s) => `<option value="${s.id}">${s.label}</option>`).join("")}</select></div>
        `,
        footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="atCreateGo">Create Task</button>`,
        onMount: (m) => m.querySelector("#atCreateGo").addEventListener("click", async () => {
          const obj = m.querySelector("#atObj").value.trim();
          if (!obj) return;
          await api.post("/api/agents/tasks", { agent_id: m.querySelector("#atAgent").value, project_id: m.querySelector("#atProj").value || null, objective: obj, status: m.querySelector("#atSt").value });
          closeModal(); toast("Agent task added", "success"); activeTab = "tasks"; draw();
        }),
      });
    });

    const body = root.querySelector("#agBody");
    if (activeTab === "profiles") {
      body.innerHTML = `
        <div class="projects-grid">
          ${profiles.map((p) => `
            <div class="card" style="display:flex;flex-direction:column;gap:8px">
              <div style="display:flex;justify-content:space-between;align-items:flex-start">
                <div>
                  <strong style="font-size:14px">${escapeHtml(p.display_name)}</strong>
                  <div class="muted" style="font-size:11px">${escapeHtml(p.provider || "Custom")}${p.model ? ` · ${escapeHtml(p.model)}` : ""}</div>
                </div>
                <span class="badge">~${Math.round((p.context_budget || 12000) / 4).toLocaleString()} tok</span>
              </div>
              <div class="secondary" style="font-size:12px">${escapeHtml(p.description || "")}</div>
              ${p.preferred_tasks ? `<div class="muted" style="font-size:11px"><strong>Best for:</strong> ${escapeHtml(p.preferred_tasks)}</div>` : ""}
              <div style="display:flex;justify-content:space-between;align-items:center;margin-top:auto;padding-top:6px;border-top:1px solid var(--border-subtle)">
                <span class="muted" style="font-size:11px">${p.last_used_at ? `Used ${escapeHtml(formatRelativeTime(p.last_used_at))}` : "Never logged"}</span>
                <button class="btn btn-sm" type="button" data-edit-prof="${escapeHtml(p.id)}">Configure</button>
              </div>
            </div>
          `).join("")}
        </div>
      `;
      body.querySelectorAll("[data-edit-prof]").forEach((btn) => btn.addEventListener("click", () => {
        const p = profiles.find((x) => x.id === btn.getAttribute("data-edit-prof"));
        if (!p) return;
        openModal({
          title: `Configure ${p.display_name}`,
          bodyHtml: `
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
              <div class="field"><label class="field-label">Provider</label><input id="epProv" class="input" value="${escapeHtml(p.provider || "")}" /></div>
              <div class="field"><label class="field-label">Model</label><input id="epMod" class="input" value="${escapeHtml(p.model || "")}" /></div>
            </div>
            <div class="field"><label class="field-label">Context Budget (chars)</label><input id="epBud" class="input" type="number" min="1000" max="128000" value="${Number(p.context_budget || 12000)}" /></div>
            <div class="field"><label class="field-label">Subscription / Plan Note (manual)</label><input id="epSub" class="input" value="${escapeHtml(p.subscription_info || "")}" /></div>
            <div class="field"><label class="field-label">Custom Instructions</label><textarea id="epInst" class="textarea" style="min-height:80px">${escapeHtml(p.instructions || "")}</textarea></div>
          `,
          footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="epSave">Save Profile</button>`,
          onMount: (m) => m.querySelector("#epSave").addEventListener("click", async () => {
            await api.post("/api/agents/profiles", { ...p, provider: m.querySelector("#epProv").value, model: m.querySelector("#epMod").value, context_budget: Number(m.querySelector("#epBud").value) || 12000, subscription_info: m.querySelector("#epSub").value, instructions: m.querySelector("#epInst").value });
            closeModal(); toast("Profile saved", "success"); draw();
          }),
        });
      }));
    } else {
      body.innerHTML = `
        <div class="toolbar"><select id="atStatusFilter" class="select" style="width:170px"><option value="all">All statuses</option>${TASK_STATUSES.map((s) => `<option value="${s.id}" ${statusFilter === s.id ? "selected" : ""}>${s.label}</option>`).join("")}</select></div>
        ${tasks.length ? `<div class="list-stack">${tasks.map((t) => `
          <div class="card">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
              <div>
                <strong>${escapeHtml(t.objective)}</strong>
                <div class="muted" style="font-size:11px;margin-top:2px">${escapeHtml(t.agent_id)}${t.project_name ? ` · ${escapeHtml(t.project_name)}` : ""} · ${escapeHtml(formatRelativeTime(t.updated_at))}</div>
              </div>
              <div style="display:flex;align-items:center;gap:6px">
                <select class="select" style="height:28px;font-size:11px;width:auto" data-at-set="${t.id}">
                  ${TASK_STATUSES.map((s) => `<option value="${s.id}" ${t.status === s.id ? "selected" : ""}>${s.label}</option>`).join("")}
                </select>
                <button class="fav-btn" type="button" data-at-del="${t.id}">${icon("trash", 13)}</button>
              </div>
            </div>
          </div>
        `).join("")}</div>` : `<div class="empty-state"><div class="empty-title">No agent tasks logged</div></div>`}
      `;
      body.querySelector("#atStatusFilter").addEventListener("change", (e) => { statusFilter = e.target.value; draw(); });
      body.querySelectorAll("[data-at-set]").forEach((sel) => sel.addEventListener("change", async () => {
        await api.patch(`/api/agents/tasks/${sel.getAttribute("data-at-set")}`, { status: sel.value });
        toast("Status updated", "success"); draw();
      }));
      body.querySelectorAll("[data-at-del]").forEach((btn) => btn.addEventListener("click", async () => {
        await api.delete(`/api/agents/tasks/${btn.getAttribute("data-at-del")}`); draw();
      }));
    }
  };

  draw();
}
