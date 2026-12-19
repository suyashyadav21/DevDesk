/**
 * AI Agent Handoff Center (DevDesk v2.0)
 * Deterministic local prompt builder, structured memory, compression modes,
 * saved templates, handoff history, and manual agent report import.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { state } from "../state.js";
import { copyText, escapeHtml, formatRelativeTime, openModal, closeModal, toast } from "../ui.js";

const SECTION_DEFS = [
  { key: "overview", label: "Project overview" },
  { key: "objective", label: "Project objective" },
  { key: "stack", label: "Technology stack" },
  { key: "architecture", label: "Architecture summary" },
  { key: "decisions", label: "Technical decisions" },
  { key: "git_branch", label: "Git branch & tracking" },
  { key: "working_tree", label: "Working tree changes" },
  { key: "recent_commits", label: "Recent commits" },
  { key: "current_milestone", label: "Active milestones" },
  { key: "pending_tasks", label: "Pending tasks" },
  { key: "completed_tasks", label: "Completed tasks" },
  { key: "known_bugs", label: "Known bugs" },
  { key: "constraints", label: "Constraints" },
  { key: "verification", label: "Verification results" },
  { key: "next_steps", label: "Next steps" },
  { key: "notes", label: "Project notes" },
  { key: "directory_tree", label: "Filtered directory tree" },
  { key: "readme_excerpt", label: "README excerpt" },
];

export async function renderAiHandoff(root, initialProjectId) {
  if (!state.projects.length) {
    root.innerHTML = `
      <div class="page-header"><div><h1 class="page-title">AI Handoff Center</h1><p class="page-subtitle">Deterministic prompt builder for local coding agents</p></div></div>
      <div class="empty-state">
        <div class="empty-icon">${icon("sparkles", 20)}</div>
        <div class="empty-title">No projects available</div>
        <div class="empty-desc">Discover or add a project first to generate AI handoff prompts.</div>
      </div>
    `;
    return;
  }

  let meta;
  try {
    meta = await api.get("/api/handoffs");
  } catch (err) {
    root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>${escapeHtml(err.message)}</span></div>`;
    return;
  }

  const profiles = meta.agent_profiles || [];
  const types = meta.handoff_types || [];
  let templates = meta.templates || [];
  let history = meta.history || [];

  let activeTab = "builder";
  let selectedPid = Number(initialProjectId) || state.projects[0].id;
  if (!state.projects.some((p) => p.id === selectedPid)) selectedPid = state.projects[0].id;
  let agentProfile = "antigravity";
  let handoffType = "continue";
  let compressionMode = "standard";
  let customMaxChars = 12000;
  let extraInstructions = "";
  let outputRequirements = "";
  let extraConstraints = "";
  const sections = Object.fromEntries(SECTION_DEFS.map((s) => [s.key, s.key !== "readme_excerpt" && s.key !== "completed_tasks"]));
  let lastResult = null;

  const generate = async (saveHistory = false) => {
    const previewEl = root.querySelector("#hfPreview");
    const statsEl = root.querySelector("#hfStats");
    if (previewEl) previewEl.textContent = "Generating prompt…";
    try {
      const res = await api.post("/api/handoffs/generate", {
        project_id: selectedPid,
        agent_profile: agentProfile,
        handoff_type: handoffType,
        sections,
        extra_instructions: extraInstructions,
        output_requirements: outputRequirements,
        extra_constraints: extraConstraints,
        compression_mode: compressionMode,
        max_chars: compressionMode === "custom" ? customMaxChars : undefined,
        save_history: saveHistory,
      });
      lastResult = res;
      if (previewEl) previewEl.textContent = res.markdown || "";
      if (statsEl) {
        statsEl.innerHTML = `
          <span class="badge">${res.char_count.toLocaleString()} chars</span>
          <span class="badge badge-accent">~${res.approx_tokens.toLocaleString()} approx tokens</span>
          <span class="badge">${escapeHtml(res.compression_mode)}</span>
          ${res.truncated ? `<span class="badge badge-warning">Trimmed (${res.omitted_sections} omitted)</span>` : ""}
        `;
      }
      if (saveHistory && res.history_item) {
        history.unshift(res.history_item);
        toast("Handoff saved to history", "success");
      }
    } catch (err) {
      if (previewEl) previewEl.textContent = `Error: ${err.message}`;
      toast(err.message, "error");
    }
  };

  const draw = () => {
    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">AI Handoff Center</h1>
          <p class="page-subtitle">Deterministic, local-only prompt builder for Antigravity, Hermes, ChatGPT &amp; more</p>
        </div>
        <div class="page-actions">
          ${activeTab === "builder" ? `
            <button class="btn" type="button" id="hfSaveTplBtn">${icon("plus", 14)}Save Template</button>
            <button class="btn" type="button" id="hfExportBtn">${icon("download", 14)}Export .md</button>
            <button class="btn btn-primary" type="button" id="hfCopyBtn">${icon("copy", 14)}Copy Prompt</button>
          ` : ""}
        </div>
      </div>

      <div class="notice warning" style="margin-bottom:14px">
        ${icon("alert", 15)}
        <span><strong>Review before sharing.</strong> No API keys or external calls are used. Sensitive files (<code>.env*</code>, credentials, keys, tokens) and arbitrary source file contents are excluded automatically.</span>
      </div>

      <div class="tabs">
        <button class="tab-btn ${activeTab === "builder" ? "active" : ""}" data-hftab="builder">Prompt Builder</button>
        <button class="tab-btn ${activeTab === "history" ? "active" : ""}" data-hftab="history">History &amp; Reports (${history.length})</button>
        <button class="tab-btn ${activeTab === "templates" ? "active" : ""}" data-hftab="templates">Saved Templates (${templates.length})</button>
      </div>

      <div id="hfTabBody"></div>
    `;

    root.querySelectorAll("[data-hftab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeTab = btn.getAttribute("data-hftab");
        draw();
      });
    });

    const body = root.querySelector("#hfTabBody");

    if (activeTab === "builder") {
      body.innerHTML = `
        <div class="ctx-layout">
          <div class="card" style="display:flex;flex-direction:column;gap:12px">
            <div class="field">
              <label class="field-label" for="hfProj">Target Project</label>
              <select id="hfProj" class="select">${state.projects.map((p) => `<option value="${p.id}" ${p.id === selectedPid ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}</select>
            </div>
            <div class="field">
              <label class="field-label" for="hfAgent">Target Agent</label>
              <select id="hfAgent" class="select">${profiles.map((p) => `<option value="${p.id}" ${p.id === agentProfile ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}</select>
            </div>
            <div class="field">
              <label class="field-label" for="hfType">Handoff Type</label>
              <select id="hfType" class="select">${types.map((t) => `<option value="${t.id}" ${t.id === handoffType ? "selected" : ""}>${escapeHtml(t.label)}</option>`).join("")}</select>
            </div>
            <div class="field">
              <label class="field-label" for="hfMode">Context Compression Mode</label>
              <select id="hfMode" class="select">
                <option value="concise" ${compressionMode === "concise" ? "selected" : ""}>Concise (~4,000 chars)</option>
                <option value="standard" ${compressionMode === "standard" ? "selected" : ""}>Standard (~12,000 chars)</option>
                <option value="detailed" ${compressionMode === "detailed" ? "selected" : ""}>Detailed (~28,000 chars)</option>
                <option value="custom" ${compressionMode === "custom" ? "selected" : ""}>Custom limit</option>
              </select>
            </div>
            ${compressionMode === "custom" ? `
              <div class="field">
                <label class="field-label" for="hfLimit">Custom Character Budget</label>
                <input id="hfLimit" class="input" type="number" min="1000" max="64000" value="${customMaxChars}" />
              </div>
            ` : ""}
            <div class="field">
              <label class="field-label" for="hfExtra">Additional Instructions</label>
              <textarea id="hfExtra" class="textarea" style="min-height:60px" placeholder="Specific task or focus area…">${escapeHtml(extraInstructions)}</textarea>
            </div>
            <div class="field">
              <label class="field-label" for="hfOut">Output Requirements</label>
              <input id="hfOut" class="input" value="${escapeHtml(outputRequirements)}" placeholder="e.g., Provide tests and concise summary" />
            </div>
            <div class="field">
              <label class="field-label" for="hfConst">Execution Constraints</label>
              <input id="hfConst" class="input" value="${escapeHtml(extraConstraints)}" placeholder="e.g., Zero external dependencies" />
            </div>
            <div>
              <div class="field-label" style="margin-bottom:6px">Included Context Sections</div>
              <div class="ctx-sections" style="max-height:220px;overflow-y:auto">
                ${SECTION_DEFS.map((s) => `
                  <label class="check-label">
                    <input type="checkbox" data-hfsec="${s.key}" ${sections[s.key] ? "checked" : ""} />
                    ${escapeHtml(s.label)}
                  </label>
                `).join("")}
              </div>
            </div>
          </div>

          <div class="card" style="padding:14px">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:10px;flex-wrap:wrap">
              <strong style="font-size:13px">Live Prompt Preview</strong>
              <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
                <div id="hfStats" style="display:flex;gap:6px;align-items:center;flex-wrap:wrap"></div>
                <button class="btn btn-sm" type="button" id="hfSaveHistBtn">Save Snapshot</button>
              </div>
            </div>
            <pre id="hfPreview" class="ctx-preview">Generating prompt…</pre>
          </div>
        </div>
      `;

      body.querySelector("#hfProj").addEventListener("change", (e) => { selectedPid = Number(e.target.value); generate(); });
      body.querySelector("#hfAgent").addEventListener("change", (e) => { agentProfile = e.target.value; generate(); });
      body.querySelector("#hfType").addEventListener("change", (e) => { handoffType = e.target.value; generate(); });
      body.querySelector("#hfMode").addEventListener("change", (e) => { compressionMode = e.target.value; draw(); });
      body.querySelector("#hfLimit")?.addEventListener("change", (e) => { customMaxChars = Number(e.target.value) || 12000; generate(); });
      body.querySelector("#hfExtra").addEventListener("input", (e) => { extraInstructions = e.target.value; generate(); });
      body.querySelector("#hfOut").addEventListener("input", (e) => { outputRequirements = e.target.value; generate(); });
      body.querySelector("#hfConst").addEventListener("input", (e) => { extraConstraints = e.target.value; generate(); });
      body.querySelectorAll("[data-hfsec]").forEach((cb) => {
        cb.addEventListener("change", () => { sections[cb.getAttribute("data-hfsec")] = cb.checked; generate(); });
      });
      body.querySelector("#hfSaveHistBtn").addEventListener("click", () => generate(true));

      root.querySelector("#hfCopyBtn")?.addEventListener("click", () => {
        if (lastResult?.markdown) copyText(lastResult.markdown, "Handoff prompt copied");
      });
      root.querySelector("#hfExportBtn")?.addEventListener("click", () => {
        if (!lastResult?.markdown) return;
        const proj = state.projects.find((p) => p.id === selectedPid);
        const filename = `${(proj?.name || "project").toLowerCase().replace(/[^a-z0-9-_]+/g, "-")}-${handoffType}-handoff.md`;
        const blob = new Blob([lastResult.markdown], { type: "text/markdown;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url; a.download = filename; document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
        toast(`Exported ${filename}`, "success");
      });
      root.querySelector("#hfSaveTplBtn")?.addEventListener("click", () => {
        openModal({
          title: "Save Handoff Template",
          bodyHtml: `<div class="field"><label class="field-label" for="tplName">Template Name</label><input id="tplName" class="input" placeholder="e.g., Antigravity Feature Build" /></div>`,
          footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="tplSaveGo">Save</button>`,
          onMount: (m) => {
            m.querySelector("#tplSaveGo").addEventListener("click", async () => {
              const name = m.querySelector("#tplName").value.trim();
              if (!name) return;
              const res = await api.post("/api/handoffs/templates", {
                name, agent_profile: agentProfile, handoff_type: handoffType, sections,
                extra_instructions: extraInstructions, output_requirements: outputRequirements,
                constraints: extraConstraints, compression_mode: compressionMode, max_chars: customMaxChars,
              });
              templates.unshift(res.template);
              closeModal();
              toast("Template saved", "success");
            });
          },
        });
      });

      generate();
    }

    if (activeTab === "history") {
      body.innerHTML = history.length ? `
        <div class="list-stack">
          ${history.map((h) => `
            <div class="card">
              <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-bottom:8px">
                <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                  <strong>${escapeHtml(h.project_name || "Project")}</strong>
                  <span class="badge badge-accent">${escapeHtml(h.agent_profile)}</span>
                  <span class="badge">${escapeHtml(h.handoff_type)}</span>
                  <span class="badge">~${Number(h.approx_tokens || 0).toLocaleString()} tokens</span>
                </div>
                <div style="display:flex;gap:6px;align-items:center">
                  <span class="muted" style="font-size:11px">${escapeHtml(formatRelativeTime(h.created_at))}</span>
                  <button class="btn btn-sm" type="button" data-copy-h="${h.id}">${icon("copy", 12)}Copy Prompt</button>
                  <button class="btn btn-sm" type="button" data-report-h="${h.id}">${icon("edit", 12)}Agent Report</button>
                  <button class="fav-btn" type="button" data-del-h="${h.id}">${icon("trash", 13)}</button>
                </div>
              </div>
              ${h.agent_report ? `<div class="muted" style="font-size:12px">Report recorded · ${escapeHtml((h.test_results_note || "").slice(0, 80) || "Click Agent Report to review")}</div>` : ""}
            </div>
          `).join("")}
        </div>
      ` : `<div class="empty-state"><div class="empty-icon">${icon("clock", 20)}</div><div class="empty-title">No handoff history yet</div><div class="empty-desc">Click "Save Snapshot" in the Prompt Builder to keep a record and attach agent completion reports.</div></div>`;

      body.querySelectorAll("[data-copy-h]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const item = history.find((x) => x.id === Number(btn.getAttribute("data-copy-h")));
          if (item) copyText(item.prompt_markdown, "Prompt copied");
        });
      });
      body.querySelectorAll("[data-del-h]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const id = Number(btn.getAttribute("data-del-h"));
          await api.delete(`/api/handoffs/history/${id}`);
          history = history.filter((x) => x.id !== id);
          draw();
        });
      });
      body.querySelectorAll("[data-report-h]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const item = history.find((x) => x.id === Number(btn.getAttribute("data-report-h")));
          if (!item) return;
          openModal({
            title: `Agent Completion Report — ${item.project_name}`,
            bodyHtml: `
              <p class="field-hint" style="margin:0">Paste an external agent's report below. DevDesk stores it locally and never silently auto-completes tasks.</p>
              <div class="field"><label class="field-label">Original Agent Report</label><textarea id="arOrig" class="textarea mono" style="min-height:110px;font-size:12px">${escapeHtml(item.agent_report || "")}</textarea></div>
              <div class="field"><label class="field-label">Completed Tasks (manual note)</label><input id="arDone" class="input" value="${escapeHtml(item.completed_tasks_note || "")}" /></div>
              <div class="field"><label class="field-label">New Issues</label><input id="arIssues" class="input" value="${escapeHtml(item.new_issues_note || "")}" /></div>
              <div class="field"><label class="field-label">Test Results</label><input id="arTests" class="input" value="${escapeHtml(item.test_results_note || "")}" /></div>
              <div class="field"><label class="field-label">Files Changed</label><input id="arFiles" class="input" value="${escapeHtml(item.files_changed_note || "")}" /></div>
              <div class="field"><label class="field-label">Next Steps</label><input id="arNext" class="input" value="${escapeHtml(item.next_steps_note || "")}" /></div>
            `,
            footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="arSave">Save Report</button>`,
            onMount: (m) => {
              m.querySelector("#arSave").addEventListener("click", async () => {
                const res = await api.patch(`/api/handoffs/history/${item.id}`, {
                  agent_report: m.querySelector("#arOrig").value,
                  completed_tasks_note: m.querySelector("#arDone").value,
                  new_issues_note: m.querySelector("#arIssues").value,
                  test_results_note: m.querySelector("#arTests").value,
                  files_changed_note: m.querySelector("#arFiles").value,
                  next_steps_note: m.querySelector("#arNext").value,
                });
                Object.assign(item, res.history_item);
                closeModal();
                toast("Agent report saved", "success");
                draw();
              });
            },
          });
        });
      });
    }

    if (activeTab === "templates") {
      body.innerHTML = templates.length ? `
        <div class="list-stack">
          ${templates.map((t) => `
            <div class="list-row">
              <div class="list-row-main">
                <div class="list-row-title">${escapeHtml(t.name)}</div>
                <div class="list-row-sub">${escapeHtml(t.agent_profile)} · ${escapeHtml(t.handoff_type)} · ${escapeHtml(t.compression_mode)}</div>
              </div>
              <div style="display:flex;gap:6px">
                <button class="btn btn-sm btn-primary" type="button" data-load-tpl="${t.id}">Load</button>
                <button class="fav-btn" type="button" data-del-tpl="${t.id}">${icon("trash", 13)}</button>
              </div>
            </div>
          `).join("")}
        </div>
      ` : `<div class="empty-state"><div class="empty-icon">${icon("fileText", 20)}</div><div class="empty-title">No saved templates</div><div class="empty-desc">Configure a prompt in the Builder and click "Save Template".</div></div>`;

      body.querySelectorAll("[data-load-tpl]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const tpl = templates.find((x) => x.id === Number(btn.getAttribute("data-load-tpl")));
          if (!tpl) return;
          agentProfile = tpl.agent_profile;
          handoffType = tpl.handoff_type;
          compressionMode = tpl.compression_mode;
          customMaxChars = tpl.max_chars || 12000;
          extraInstructions = tpl.extra_instructions || "";
          outputRequirements = tpl.output_requirements || "";
          extraConstraints = tpl.constraints || "";
          if (tpl.sections) Object.assign(sections, tpl.sections);
          activeTab = "builder";
          toast(`Loaded "${tpl.name}"`, "info");
          draw();
        });
      });
      body.querySelectorAll("[data-del-tpl]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const id = Number(btn.getAttribute("data-del-tpl"));
          await api.delete(`/api/handoffs/templates/${id}`);
          templates = templates.filter((x) => x.id !== id);
          draw();
        });
      });
    }
  };

  draw();
}
