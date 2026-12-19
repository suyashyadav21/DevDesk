/**
 * Unified AI Workflow Center (DevDesk v3.3.0)
 * Connects Projects, Agent Profiles, Handoffs, Agent Tasks, Quota deltas &
 * Completion Reports into a single guided local workflow timeline.
 */

import { api } from "../api.js";
import { clearDraft, loadDraft, saveDraft } from "../drafts.js";
import { icon } from "../icons.js";
import { state } from "../state.js";
import { closeModal, copyText, escapeHtml, formatRelativeTime, openModal, renderSafeMarkdown, toast } from "../ui.js";

const WF_STATUSES = [
  { id: "draft", label: "Draft" },
  { id: "ready", label: "Ready" },
  { id: "running", label: "Running" },
  { id: "awaiting_approval", label: "Awaiting Approval" },
  { id: "needs_review", label: "Needs Review" },
  { id: "completed", label: "Completed" },
  { id: "failed", label: "Failed" },
];

export async function renderAiWorkflows(root) {
  let activeTab = "timeline";
  let statusFilter = "all";

  const draw = async () => {
    let data;
    try { data = await api.get("/api/ai-workflows"); }
    catch (err) { root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>${escapeHtml(err.message)}</span></div>`; return; }
    const workflows = (data.workflows || []).filter((w) => statusFilter === "all" || w.status === statusFilter);
    const profiles = data.profiles || [];
    const types = data.handoff_types || [];

    const openCreateModal = (parentWf = null) => {
      openModal({
        title: parentWf ? `Follow-up Workflow — ${parentWf.project_name || "Project"}` : "New Guided AI Workflow",
        bodyHtml: `
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
            <div class="field"><label class="field-label">Project</label><select id="wfProj" class="select"><option value="">None</option>${state.projects.map((p) => `<option value="${p.id}" ${Number(parentWf?.project_id) === p.id ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}</select></div>
            <div class="field"><label class="field-label">Agent Profile</label><select id="wfAgent" class="select">${profiles.map((p) => `<option value="${escapeHtml(p.id)}" ${parentWf?.agent_id === p.id ? "selected" : ""}>${escapeHtml(p.display_name)}</option>`).join("")}</select></div>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
            <div class="field"><label class="field-label">Task Type</label><select id="wfType" class="select">${types.map((t) => `<option value="${escapeHtml(t.id)}">${escapeHtml(t.label)}</option>`).join("")}</select></div>
            <div class="field"><label class="field-label">Quota Before % (optional, manual)</label><input id="wfQBefore" class="input" type="number" min="0" max="100" step="0.1" placeholder="e.g., 15" /></div>
          </div>
          <div class="field"><label class="field-label">Objective</label><input id="wfObj" class="input" value="${escapeHtml(parentWf?.next_steps ? `Follow-up: ${parentWf.next_steps}` : "")}" placeholder="What should the AI agent accomplish?" required /></div>
          <div class="field"><label class="field-label">Prompt Preview (auto-generated or editable)</label><div id="wfPromptRecover"></div><textarea id="wfPrompt" class="textarea mono" style="min-height:130px;font-size:12px" placeholder="Click 'Generate from Project' or paste your prompt…"></textarea></div>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap">
            <button class="btn btn-sm" type="button" id="wfGenBtn">${icon("sparkles", 12)}Generate from Project</button>
            <div style="display:flex;gap:12px">
              <label class="check-label"><input id="wfLinkHandoff" type="checkbox" checked />Save Handoff</label>
              <label class="check-label"><input id="wfLinkTask" type="checkbox" checked />Create Agent Task</label>
            </div>
          </div>
        `,
        footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="wfSaveBtn">Create Workflow</button>`,
        onMount: (m) => {
          const pKey = `wf_prompt:${parentWf?.id || "new"}`;
          const pTa = m.querySelector("#wfPrompt");
          const pRec = loadDraft(pKey);
          if (pRec?.value) {
            const recEl = m.querySelector("#wfPromptRecover");
            recEl.innerHTML = `<div class="notice warning" style="margin-bottom:6px;display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:11.5px"><span>Recovered prompt draft</span><span style="display:flex;gap:6px"><button class="btn btn-sm btn-primary" type="button" id="wfPromptRestore">Restore</button><button class="btn btn-sm" type="button" id="wfPromptDiscard">Discard</button></span></div>`;
            recEl.querySelector("#wfPromptRestore").addEventListener("click", () => { pTa.value = pRec.value; recEl.innerHTML = ""; });
            recEl.querySelector("#wfPromptDiscard").addEventListener("click", () => { clearDraft(pKey); recEl.innerHTML = ""; });
          }
          let pTimer = null;
          pTa.addEventListener("input", () => { clearTimeout(pTimer); pTimer = setTimeout(() => saveDraft(pKey, pTa.value), 400); });
          m.querySelector("#wfGenBtn").addEventListener("click", async () => {
            const pid = m.querySelector("#wfProj").value;
            if (!pid) { toast("Select a project first", "warning"); return; }
            try {
              const res = await api.post("/api/handoffs/generate", {
                project_id: Number(pid),
                agent_profile: m.querySelector("#wfAgent").value,
                handoff_type: m.querySelector("#wfType").value,
                extra_instructions: m.querySelector("#wfObj").value.trim(),
                compression_mode: "standard",
              });
              m.querySelector("#wfPrompt").value = res.markdown || "";
              toast("Prompt generated", "success");
            } catch (err) { toast(err.message, "error"); }
          });
          m.querySelector("#wfSaveBtn").addEventListener("click", async () => {
            const obj = m.querySelector("#wfObj").value.trim();
            if (!obj) { toast("Objective is required", "warning"); return; }
            const created = await api.post("/api/ai-workflows", {
              project_id: m.querySelector("#wfProj").value || null,
              agent_id: m.querySelector("#wfAgent").value,
              task_type: m.querySelector("#wfType").value,
              objective: obj,
              prompt_markdown: m.querySelector("#wfPrompt").value,
              quota_before: m.querySelector("#wfQBefore").value || null,
              parent_workflow_id: parentWf?.id || null,
              create_handoff: m.querySelector("#wfLinkHandoff").checked,
              create_agent_task: m.querySelector("#wfLinkTask").checked,
            });
            closeModal();
            clearDraft(`wf_prompt:${parentWf?.id || "new"}`);
            if (created.workflow?.prompt_markdown) {
              copyText(created.workflow.prompt_markdown, "Workflow created & prompt copied!");
            } else {
              toast("Workflow created", "success");
            }
            draw();
          });
        },
      });
    };

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">AI Workflow Center</h1>
          <p class="page-subtitle">End-to-end local loop: Project → Prompt → Handoff → Agent Task → Report → Follow-up</p>
        </div>
        <div class="page-actions">
          <button class="btn btn-primary btn-sm" type="button" id="wfNewBtn">${icon("plus", 13)}New Workflow</button>
        </div>
      </div>

      <div class="notice" style="margin-bottom:12px">${icon("info", 15)}<span>All execution statuses, reports, and quota readings are <strong>manually recorded</strong>. DevDesk never contacts or executes external AI agents.</span></div>

      <div class="toolbar">
        <div class="toolbar-group">
          <select id="wfStatusFilter" class="select" style="width:170px">
            <option value="all">All statuses</option>
            ${WF_STATUSES.map((s) => `<option value="${s.id}" ${statusFilter === s.id ? "selected" : ""}>${s.label}</option>`).join("")}
          </select>
        </div>
      </div>

      ${workflows.length ? `
        <div class="list-stack">
          ${workflows.map((w) => `
            <div class="card">
              <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;flex-wrap:wrap;margin-bottom:8px">
                <div>
                  <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                    <strong style="font-size:14px">${escapeHtml(w.objective)}</strong>
                    <span class="badge badge-accent">${escapeHtml(w.agent_id)}</span>
                    ${w.project_name ? `<span class="badge">${escapeHtml(w.project_name)}</span>` : ""}
                    ${w.parent_workflow_id ? `<span class="badge">Follow-up #${w.parent_workflow_id}</span>` : ""}
                    ${w.estimated_consumption !== null ? `<span class="badge badge-warning">Est. -${w.estimated_consumption}% quota</span>` : ""}
                  </div>
                  <div class="muted" style="font-size:11px;margin-top:3px">
                    Created ${escapeHtml(formatRelativeTime(w.created_at))}
                    ${w.handoff_id ? ` · Handoff #${w.handoff_id}` : ""}
                    ${w.agent_task_id ? ` · Task #${w.agent_task_id}` : ""}
                  </div>
                </div>
                <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                  <select class="select" style="height:28px;font-size:11px;width:auto" data-wf-st="${w.id}">
                    ${WF_STATUSES.map((s) => `<option value="${s.id}" ${w.status === s.id ? "selected" : ""}>${s.label}</option>`).join("")}
                  </select>
                  ${w.prompt_markdown ? `<button class="btn btn-sm" type="button" data-wf-copy="${w.id}">${icon("copy", 12)}Prompt</button>` : ""}
                  <button class="btn btn-sm" type="button" data-wf-report="${w.id}">${icon("edit", 12)}Report &amp; Quota</button>
                  <button class="btn btn-sm" type="button" data-wf-follow="${w.id}">${icon("arrowRight", 12)}Follow-up</button>
                  <button class="fav-btn" type="button" data-wf-del="${w.id}">${icon("trash", 13)}</button>
                </div>
              </div>
              ${w.verified_results || w.issues || w.next_steps ? `
                <div style="font-size:12px;padding-top:8px;border-top:1px solid var(--border-subtle);display:flex;flex-direction:column;gap:3px">
                  ${w.verified_results ? `<div><strong>Verified:</strong> ${escapeHtml(w.verified_results)}</div>` : ""}
                  ${w.issues ? `<div><strong>Issues:</strong> ${escapeHtml(w.issues)}</div>` : ""}
                  ${w.next_steps ? `<div><strong>Next step:</strong> ${escapeHtml(w.next_steps)}</div>` : ""}
                </div>
              ` : ""}
              ${w.completion_report ? `<details style="margin-top:8px"><summary class="muted" style="cursor:pointer;font-size:11.5px">View imported completion report (sanitized)</summary><div class="code-block" style="margin-top:6px;max-height:180px;overflow:auto">${renderSafeMarkdown(w.completion_report)}</div></details>` : ""}
            </div>
          `).join("")}
        </div>
      ` : `
        <div class="empty-state">
          <div class="empty-icon">${icon("sparkles", 20)}</div>
          <div class="empty-title">No AI workflows yet</div>
          <div class="empty-desc">Start a guided workflow to link your prompt, handoff snapshot, agent task, completion report, and manual quota readings.</div>
        </div>
      `}
    `;

    root.querySelector("#wfNewBtn").addEventListener("click", () => openCreateModal(null));
    root.querySelector("#wfStatusFilter").addEventListener("change", (e) => { statusFilter = e.target.value; draw(); });
    root.querySelectorAll("[data-wf-st]").forEach((sel) => sel.addEventListener("change", async () => {
      await api.patch(`/api/ai-workflows/${sel.getAttribute("data-wf-st")}`, { status: sel.value });
      toast("Workflow status updated", "success"); draw();
    }));
    root.querySelectorAll("[data-wf-copy]").forEach((btn) => btn.addEventListener("click", () => {
      const wf = workflows.find((x) => x.id === Number(btn.getAttribute("data-wf-copy")));
      if (wf) copyText(wf.prompt_markdown, "Prompt copied");
    }));
    root.querySelectorAll("[data-wf-follow]").forEach((btn) => btn.addEventListener("click", () => {
      const wf = workflows.find((x) => x.id === Number(btn.getAttribute("data-wf-follow")));
      if (wf) openCreateModal(wf);
    }));
    root.querySelectorAll("[data-wf-del]").forEach((btn) => btn.addEventListener("click", async () => {
      await api.delete(`/api/ai-workflows/${btn.getAttribute("data-wf-del")}`); draw();
    }));
    root.querySelectorAll("[data-wf-report]").forEach((btn) => btn.addEventListener("click", () => {
      const wf = workflows.find((x) => x.id === Number(btn.getAttribute("data-wf-report")));
      if (!wf) return;
      openModal({
        title: `Report & Manual Quota — ${wf.objective}`,
        bodyHtml: `
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
            <div class="field"><label class="field-label">Quota Before % (manual)</label><input id="wrQB" class="input" type="number" min="0" max="100" step="0.1" value="${wf.quota_before ?? ""}" /></div>
            <div class="field"><label class="field-label">Quota After % (manual)</label><input id="wrQA" class="input" type="number" min="0" max="100" step="0.1" value="${wf.quota_after ?? ""}" /></div>
          </div>
          <div class="field"><label class="field-label">Imported Completion Report (stored safely)</label><div id="wrRepRecover"></div><textarea id="wrRep" class="textarea mono" style="min-height:110px;font-size:12px">${escapeHtml(wf.completion_report || "")}</textarea></div>
          <div class="field"><label class="field-label">Verified Results</label><input id="wrVer" class="input" value="${escapeHtml(wf.verified_results || "")}" /></div>
          <div class="field"><label class="field-label">Outstanding Issues</label><input id="wrIss" class="input" value="${escapeHtml(wf.issues || "")}" /></div>
          <div class="field"><label class="field-label">Next Steps</label><input id="wrNext" class="input" value="${escapeHtml(wf.next_steps || "")}" /></div>
        `,
        footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="wrSave">Save Report</button>`,
        onMount: (m) => {
          const rKey = `wf_report:${wf.id}`;
          const rTa = m.querySelector("#wrRep");
          const rRec = loadDraft(rKey);
          if (rRec?.value && rRec.value !== (wf.completion_report || "")) {
            const recEl = m.querySelector("#wrRepRecover");
            recEl.innerHTML = `<div class="notice warning" style="margin-bottom:6px;display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:11.5px"><span>Recovered report draft</span><span style="display:flex;gap:6px"><button class="btn btn-sm btn-primary" type="button" id="wrRepRestore">Restore</button><button class="btn btn-sm" type="button" id="wrRepDiscard">Discard</button></span></div>`;
            recEl.querySelector("#wrRepRestore").addEventListener("click", () => { rTa.value = rRec.value; recEl.innerHTML = ""; });
            recEl.querySelector("#wrRepDiscard").addEventListener("click", () => { clearDraft(rKey); recEl.innerHTML = ""; });
          }
          let rTimer = null;
          rTa.addEventListener("input", () => { clearTimeout(rTimer); rTimer = setTimeout(() => saveDraft(rKey, rTa.value), 400); });
          m.querySelector("#wrSave").addEventListener("click", async () => {
            await api.patch(`/api/ai-workflows/${wf.id}`, {
              quota_before: m.querySelector("#wrQB").value || null,
              quota_after: m.querySelector("#wrQA").value || null,
              completion_report: rTa.value,
              verified_results: m.querySelector("#wrVer").value,
              issues: m.querySelector("#wrIss").value,
              next_steps: m.querySelector("#wrNext").value,
            });
            clearDraft(rKey);
            closeModal(); toast("Report & quota saved", "success"); draw();
          });
        },
      });
    }));
  };

  draw();
}
