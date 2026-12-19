/**
 * AI Agent Handoff Center (DevDesk v2.1)
 * Resizable split-pane workspace, editable raw/rendered preview, fullscreen editor,
 * draft persistence, searchable history, secret-warning heuristic & report import.
 */

import { api } from "../api.js";
import { clearDraft, loadDraft, saveDraft } from "../drafts.js";
import { icon } from "../icons.js";
import { state } from "../state.js";
import { closeModal, copyText, escapeHtml, formatRelativeTime, openModal, renderSafeMarkdown, toast } from "../ui.js";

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
    root.innerHTML = `<div class="page-header"><div><h1 class="page-title">AI Handoff Center</h1></div></div><div class="empty-state"><div class="empty-icon">${icon("sparkles", 20)}</div><div class="empty-title">No projects available</div><div class="empty-desc">Discover or add a project first to generate AI handoff prompts.</div></div>`;
    return;
  }

  let meta;
  try { meta = await api.get("/api/handoffs"); }
  catch (err) { root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>${escapeHtml(err.message)}</span></div>`; return; }

  const profiles = meta.agent_profiles || [];
  const types = meta.handoff_types || [];
  let templates = meta.templates || [];
  let history = meta.history || [];

  const draftKey = "devdesk_handoff_draft_v21";
  let savedDraft = {};
  try { savedDraft = JSON.parse(localStorage.getItem(draftKey) || "{}"); } catch { savedDraft = {}; }

  let activeTab = "builder";
  let previewMode = "raw"; // raw | rendered
  let fullscreen = false;
  let historyFilter = "";
  let selectedPid = Number(initialProjectId) || Number(savedDraft.project_id) || state.projects[0].id;
  if (!state.projects.some((p) => p.id === selectedPid)) selectedPid = state.projects[0].id;
  let agentProfile = savedDraft.agentProfile || "antigravity";
  let handoffType = savedDraft.handoffType || "continue";
  let compressionMode = savedDraft.compressionMode || "standard";
  let customMaxChars = Number(savedDraft.customMaxChars) || 12000;
  let extraInstructions = savedDraft.extraInstructions || "";
  let outputRequirements = savedDraft.outputRequirements || "";
  let extraConstraints = savedDraft.extraConstraints || "";
  let manualEditedText = null;
  let splitLeftPx = Number(localStorage.getItem("devdesk_handoff_split") || 340);
  const sections = Object.fromEntries(SECTION_DEFS.map((s) => [s.key, savedDraft.sections?.[s.key] ?? (s.key !== "readme_excerpt" && s.key !== "completed_tasks")]));
  let lastResult = null;
  let secretWarnings = [];

  const persistDraft = () => {
    try {
      localStorage.setItem(draftKey, JSON.stringify({
        project_id: selectedPid, agentProfile, handoffType, compressionMode, customMaxChars,
        extraInstructions, outputRequirements, extraConstraints, sections,
      }));
    } catch { /* ignore */ }
  };

  const generate = async (saveHistory = false) => {
    persistDraft();
    const previewEl = root.querySelector("#hfPreview");
    const statsEl = root.querySelector("#hfStats");
    const warnEl = root.querySelector("#hfSecretWarn");
    try {
      const res = await api.post("/api/handoffs/generate", {
        project_id: selectedPid, agent_profile: agentProfile, handoff_type: handoffType,
        sections, extra_instructions: extraInstructions, output_requirements: outputRequirements,
        extra_constraints: extraConstraints, compression_mode: compressionMode,
        max_chars: compressionMode === "custom" ? customMaxChars : undefined,
        save_history: saveHistory,
      });
      lastResult = res;
      secretWarnings = res.secret_warnings || [];
      const currentText = manualEditedText !== null && !saveHistory ? manualEditedText : (res.markdown || "");
      if (saveHistory) manualEditedText = null;

      if (previewEl) {
        if (previewMode === "rendered") previewEl.innerHTML = renderSafeMarkdown(currentText);
        else previewEl.value = currentText;
      }
      if (statsEl) {
        const chars = currentText.length;
        const approx = Math.max(1, Math.round(chars / 4));
        statsEl.innerHTML = `
          <span class="badge">${chars.toLocaleString()} chars</span>
          <span class="badge badge-accent">~${approx.toLocaleString()} tokens</span>
          ${manualEditedText !== null ? `<span class="badge badge-warning">Edited</span>` : ""}
          ${res.truncated ? `<span class="badge badge-warning">Trimmed (${res.omitted_sections})</span>` : ""}
        `;
      }
      if (warnEl) {
        warnEl.style.display = secretWarnings.length ? "flex" : "none";
        if (secretWarnings.length) {
          warnEl.innerHTML = `${icon("alert", 15)}<span><strong>Possible credential detected:</strong> ${escapeHtml(secretWarnings.join(", "))}. Heuristic check only — review manually before sharing.</span>`;
        }
      }
      if (saveHistory && res.history_item) {
        history.unshift(res.history_item);
        toast("Snapshot saved to history", "success");
      }
    } catch (err) {
      toast(err.message, "error");
    }
  };

  const draw = () => {
    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">AI Handoff Center</h1>
          <p class="page-subtitle">Deterministic prompt workspace — local templates, editable preview &amp; history</p>
        </div>
        <div class="page-actions">
          ${activeTab === "builder" ? `
            <button class="btn btn-sm" type="button" id="hfSaveTplBtn">${icon("plus", 13)}Save Template</button>
            <button class="btn btn-sm" type="button" id="hfExportBtn">${icon("download", 13)}Export .md</button>
            <button class="btn btn-sm btn-primary" type="button" id="hfCopyBtn">${icon("copy", 13)}Copy Prompt</button>
          ` : ""}
        </div>
      </div>

      <div class="notice warning" style="margin-bottom:10px">
        ${icon("alert", 15)}
        <span>Automatic exclusions skip <code>.env*</code>, keys, credentials, and source code, but do <strong>not</strong> guarantee manually entered text is secret-free. Review before sharing externally.</span>
      </div>
      <div id="hfSecretWarn" class="notice warning" style="display:none;margin-bottom:10px;border-color:var(--error);background:var(--error-soft)"></div>

      <div class="tabs">
        <button class="tab-btn ${activeTab === "builder" ? "active" : ""}" data-hftab="builder">Prompt Workspace</button>
        <button class="tab-btn ${activeTab === "history" ? "active" : ""}" data-hftab="history">History &amp; Reports (${history.length})</button>
        <button class="tab-btn ${activeTab === "templates" ? "active" : ""}" data-hftab="templates">Templates (${templates.length})</button>
      </div>

      <div id="hfTabBody"></div>
    `;

    root.querySelectorAll("[data-hftab]").forEach((btn) => btn.addEventListener("click", () => { activeTab = btn.getAttribute("data-hftab"); draw(); }));
    const body = root.querySelector("#hfTabBody");

    if (activeTab === "builder") {
      body.innerHTML = `
        <div class="${fullscreen ? "distraction-free" : "split-pane"}" id="hfSplit" style="--split-left:${splitLeftPx}px">
          ${fullscreen ? "" : `
            <div class="card" style="display:flex;flex-direction:column;gap:10px">
              <div class="field"><label class="field-label">Target Project</label><select id="hfProj" class="select">${state.projects.map((p) => `<option value="${p.id}" ${p.id === selectedPid ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}</select></div>
              <div class="field"><label class="field-label">Target Agent</label><select id="hfAgent" class="select">${profiles.map((p) => `<option value="${p.id}" ${p.id === agentProfile ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}</select></div>
              <div class="field"><label class="field-label">Handoff Type</label><select id="hfType" class="select">${types.map((t) => `<option value="${t.id}" ${t.id === handoffType ? "selected" : ""}>${escapeHtml(t.label)}</option>`).join("")}</select></div>
              <div class="field"><label class="field-label">Context Budget</label>
                <select id="hfMode" class="select">
                  <option value="concise" ${compressionMode === "concise" ? "selected" : ""}>Concise (~4,000 chars)</option>
                  <option value="standard" ${compressionMode === "standard" ? "selected" : ""}>Standard (~12,000 chars)</option>
                  <option value="detailed" ${compressionMode === "detailed" ? "selected" : ""}>Detailed (~28,000 chars)</option>
                  <option value="custom" ${compressionMode === "custom" ? "selected" : ""}>Custom limit</option>
                </select>
              </div>
              ${compressionMode === "custom" ? `<div class="field"><label class="field-label">Max Chars</label><input id="hfLimit" class="input" type="number" min="1000" max="64000" value="${customMaxChars}" /></div>` : ""}
              <div class="field"><label class="field-label">Additional Instructions</label><textarea id="hfExtra" class="textarea" style="min-height:56px">${escapeHtml(extraInstructions)}</textarea></div>
              <div class="field"><label class="field-label">Output Requirements</label><input id="hfOut" class="input" value="${escapeHtml(outputRequirements)}" /></div>
              <div class="field"><label class="field-label">Constraints</label><input id="hfConst" class="input" value="${escapeHtml(extraConstraints)}" /></div>
              <details open>
                <summary class="field-label" style="cursor:pointer;margin-bottom:6px">Included Context Sections</summary>
                <div class="ctx-sections" style="max-height:200px;overflow-y:auto">
                  ${SECTION_DEFS.map((s) => `<label class="check-label"><input type="checkbox" data-hfsec="${s.key}" ${sections[s.key] ? "checked" : ""} />${escapeHtml(s.label)}</label>`).join("")}
                </div>
              </details>
            </div>
            <div class="split-handle" id="hfHandle" title="Drag to resize"></div>
          `}

          <div class="card" style="padding:14px;display:flex;flex-direction:column;gap:10px;${fullscreen ? "flex:1" : ""}">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">
              <div style="display:flex;align-items:center;gap:8px">
                <div class="segmented">
                  <button class="seg-btn ${previewMode === "raw" ? "active" : ""}" type="button" data-pmode="raw">Raw Editor</button>
                  <button class="seg-btn ${previewMode === "rendered" ? "active" : ""}" type="button" data-pmode="rendered">Rendered</button>
                </div>
                <div id="hfStats" style="display:flex;gap:5px;flex-wrap:wrap"></div>
              </div>
              <div style="display:flex;gap:6px">
                ${manualEditedText !== null ? `<button class="btn btn-sm btn-ghost" type="button" id="hfResetEditBtn">Reset Edits</button>` : ""}
                <button class="btn btn-sm" type="button" id="hfSaveHistBtn">Save Snapshot</button>
                <button class="btn btn-sm" type="button" id="hfFullBtn">${fullscreen ? "Exit Fullscreen" : "Fullscreen"}</button>
              </div>
            </div>
            ${previewMode === "raw"
              ? `<textarea id="hfPreview" class="ctx-preview" style="width:100%;resize:vertical;${fullscreen ? "flex:1;max-height:none" : "min-height:480px"}"></textarea>`
              : `<div id="hfPreview" class="ctx-preview" style="font-family:var(--font-sans);${fullscreen ? "flex:1;max-height:none" : "min-height:480px"}"></div>`}
          </div>
        </div>
      `;

      // Split resize drag
      const handle = body.querySelector("#hfHandle");
      const split = body.querySelector("#hfSplit");
      handle?.addEventListener("mousedown", (e) => {
        e.preventDefault();
        handle.classList.add("dragging");
        const startX = e.clientX;
        const startW = splitLeftPx;
        const onMove = (ev) => {
          splitLeftPx = Math.max(260, Math.min(540, startW + (ev.clientX - startX)));
          split.style.setProperty("--split-left", `${splitLeftPx}px`);
        };
        const onUp = () => {
          handle.classList.remove("dragging");
          localStorage.setItem("devdesk_handoff_split", String(splitLeftPx));
          document.removeEventListener("mousemove", onMove);
          document.removeEventListener("mouseup", onUp);
        };
        document.addEventListener("mousemove", onMove);
        document.addEventListener("mouseup", onUp);
      });

      body.querySelector("#hfProj")?.addEventListener("change", (e) => { selectedPid = Number(e.target.value); manualEditedText = null; generate(); });
      body.querySelector("#hfAgent")?.addEventListener("change", (e) => { agentProfile = e.target.value; generate(); });
      body.querySelector("#hfType")?.addEventListener("change", (e) => { handoffType = e.target.value; generate(); });
      body.querySelector("#hfMode")?.addEventListener("change", (e) => { compressionMode = e.target.value; draw(); });
      body.querySelector("#hfLimit")?.addEventListener("change", (e) => { customMaxChars = Number(e.target.value) || 12000; generate(); });
      body.querySelector("#hfExtra")?.addEventListener("input", (e) => { extraInstructions = e.target.value; generate(); });
      body.querySelector("#hfOut")?.addEventListener("input", (e) => { outputRequirements = e.target.value; generate(); });
      body.querySelector("#hfConst")?.addEventListener("input", (e) => { extraConstraints = e.target.value; generate(); });
      body.querySelectorAll("[data-hfsec]").forEach((cb) => cb.addEventListener("change", () => { sections[cb.getAttribute("data-hfsec")] = cb.checked; manualEditedText = null; generate(); }));
      body.querySelectorAll("[data-pmode]").forEach((btn) => btn.addEventListener("click", () => { previewMode = btn.getAttribute("data-pmode"); draw(); }));
      body.querySelector("#hfFullBtn").addEventListener("click", () => { fullscreen = !fullscreen; draw(); });
      body.querySelector("#hfResetEditBtn")?.addEventListener("click", () => { manualEditedText = null; clearDraft(`handoff:${selectedPid}`); draw(); });
      body.querySelector("#hfSaveHistBtn").addEventListener("click", () => { clearDraft(`handoff:${selectedPid}`); generate(true); });
      if (previewMode === "raw") {
        body.querySelector("#hfPreview")?.addEventListener("input", (e) => {
          manualEditedText = e.target.value;
          saveDraft(`handoff:${selectedPid}`, manualEditedText);
          const statsEl = root.querySelector("#hfStats");
          if (statsEl) statsEl.innerHTML = `<span class="badge">${manualEditedText.length.toLocaleString()} chars</span><span class="badge badge-accent">~${Math.max(1, Math.round(manualEditedText.length / 4)).toLocaleString()} tokens</span><span class="badge badge-warning">Edited</span>`;
        });
      }

      root.querySelector("#hfCopyBtn")?.addEventListener("click", () => {
        const text = manualEditedText !== null ? manualEditedText : (lastResult?.markdown || "");
        if (text) copyText(text, "Handoff prompt copied");
      });
      root.querySelector("#hfExportBtn")?.addEventListener("click", () => {
        const text = manualEditedText !== null ? manualEditedText : (lastResult?.markdown || "");
        if (!text) return;
        const proj = state.projects.find((p) => p.id === selectedPid);
        const blob = new Blob([text], { type: "text/markdown;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url; a.download = `${(proj?.name || "project").toLowerCase().replace(/[^a-z0-9-_]+/g, "-")}-${handoffType}-handoff.md`;
        document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
      });
      root.querySelector("#hfSaveTplBtn")?.addEventListener("click", () => {
        openModal({
          title: "Save Handoff Template",
          bodyHtml: `<div class="field"><label class="field-label">Template Name</label><input id="tplName" class="input" placeholder="e.g., Antigravity Feature Build" /></div>`,
          footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="tplSaveGo">Save</button>`,
          onMount: (m) => m.querySelector("#tplSaveGo").addEventListener("click", async () => {
            const name = m.querySelector("#tplName").value.trim();
            if (!name) return;
            const res = await api.post("/api/handoffs/templates", { name, agent_profile: agentProfile, handoff_type: handoffType, sections, extra_instructions: extraInstructions, output_requirements: outputRequirements, constraints: extraConstraints, compression_mode: compressionMode, max_chars: customMaxChars });
            templates.unshift(res.template); closeModal(); toast("Template saved", "success");
          }),
        });
      });

      generate();
    }

    if (activeTab === "history") {
      const filtered = historyFilter.trim()
        ? history.filter((h) => `${h.project_name} ${h.handoff_type} ${h.agent_profile} ${h.prompt_markdown}`.toLowerCase().includes(historyFilter.trim().toLowerCase()))
        : history;
      body.innerHTML = `
        <div class="search-wrap" style="max-width:340px;margin-bottom:12px">${icon("search", 14)}<input id="hfHistSearch" class="input" type="search" placeholder="Search history…" value="${escapeHtml(historyFilter)}" /></div>
        ${filtered.length ? `<div class="list-stack">${filtered.map((h) => `
          <div class="card">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap">
              <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                <strong>${escapeHtml(h.project_name || "Project")}</strong>
                <span class="badge badge-accent">${escapeHtml(h.agent_profile)}</span>
                <span class="badge">${escapeHtml(h.handoff_type)}</span>
                <span class="badge">~${Number(h.approx_tokens || 0).toLocaleString()} tokens</span>
              </div>
              <div style="display:flex;gap:6px;align-items:center">
                <span class="muted" style="font-size:11px">${escapeHtml(formatRelativeTime(h.created_at))}</span>
                <button class="btn btn-sm" type="button" data-copy-h="${h.id}">${icon("copy", 12)}Copy</button>
                <button class="btn btn-sm" type="button" data-report-h="${h.id}">${icon("edit", 12)}Report</button>
                <button class="fav-btn" type="button" data-del-h="${h.id}">${icon("trash", 13)}</button>
              </div>
            </div>
          </div>
        `).join("")}</div>` : `<div class="empty-state"><div class="empty-title">No matching handoff snapshots</div></div>`}
      `;
      body.querySelector("#hfHistSearch").addEventListener("input", (e) => { historyFilter = e.target.value; draw(); });
      body.querySelectorAll("[data-copy-h]").forEach((btn) => btn.addEventListener("click", () => { const it = history.find((x) => x.id === Number(btn.getAttribute("data-copy-h"))); if (it) copyText(it.prompt_markdown, "Prompt copied"); }));
      body.querySelectorAll("[data-del-h]").forEach((btn) => btn.addEventListener("click", async () => { const id = Number(btn.getAttribute("data-del-h")); await api.delete(`/api/handoffs/history/${id}`); history = history.filter((x) => x.id !== id); draw(); }));
      body.querySelectorAll("[data-report-h]").forEach((btn) => btn.addEventListener("click", () => {
        const item = history.find((x) => x.id === Number(btn.getAttribute("data-report-h")));
        if (!item) return;
        openModal({
          title: `Agent Completion Report — ${item.project_name}`,
          bodyHtml: `
            <p class="field-hint" style="margin:0">Paste an external agent's report below. Stored locally; DevDesk never silently auto-completes tasks.</p>
            <div class="field"><label class="field-label">Original Report</label><textarea id="arOrig" class="textarea mono" style="min-height:110px;font-size:12px">${escapeHtml(item.agent_report || "")}</textarea></div>
            <div class="field"><label class="field-label">Completed Tasks</label><input id="arDone" class="input" value="${escapeHtml(item.completed_tasks_note || "")}" /></div>
            <div class="field"><label class="field-label">New Issues</label><input id="arIssues" class="input" value="${escapeHtml(item.new_issues_note || "")}" /></div>
            <div class="field"><label class="field-label">Test Results</label><input id="arTests" class="input" value="${escapeHtml(item.test_results_note || "")}" /></div>
            <div class="field"><label class="field-label">Files Changed</label><input id="arFiles" class="input" value="${escapeHtml(item.files_changed_note || "")}" /></div>
            <div class="field"><label class="field-label">Next Steps</label><input id="arNext" class="input" value="${escapeHtml(item.next_steps_note || "")}" /></div>
          `,
          footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="arSave">Save Report</button>`,
          onMount: (m) => m.querySelector("#arSave").addEventListener("click", async () => {
            const res = await api.patch(`/api/handoffs/history/${item.id}`, {
              agent_report: m.querySelector("#arOrig").value, completed_tasks_note: m.querySelector("#arDone").value,
              new_issues_note: m.querySelector("#arIssues").value, test_results_note: m.querySelector("#arTests").value,
              files_changed_note: m.querySelector("#arFiles").value, next_steps_note: m.querySelector("#arNext").value,
            });
            Object.assign(item, res.history_item); closeModal(); toast("Agent report saved", "success"); draw();
          }),
        });
      }));
    }

    if (activeTab === "templates") {
      body.innerHTML = templates.length ? `<div class="list-stack">${templates.map((t) => `
        <div class="list-row"><div class="list-row-main"><div class="list-row-title">${escapeHtml(t.name)}</div><div class="list-row-sub">${escapeHtml(t.agent_profile)} · ${escapeHtml(t.handoff_type)} · ${escapeHtml(t.compression_mode)}</div></div>
        <div style="display:flex;gap:6px"><button class="btn btn-sm btn-primary" type="button" data-load-tpl="${t.id}">Load</button><button class="fav-btn" type="button" data-del-tpl="${t.id}">${icon("trash", 13)}</button></div></div>
      `).join("")}</div>` : `<div class="empty-state"><div class="empty-title">No saved templates</div></div>`;
      body.querySelectorAll("[data-load-tpl]").forEach((btn) => btn.addEventListener("click", () => {
        const tpl = templates.find((x) => x.id === Number(btn.getAttribute("data-load-tpl")));
        if (!tpl) return;
        agentProfile = tpl.agent_profile; handoffType = tpl.handoff_type; compressionMode = tpl.compression_mode;
        customMaxChars = tpl.max_chars || 12000; extraInstructions = tpl.extra_instructions || "";
        outputRequirements = tpl.output_requirements || ""; extraConstraints = tpl.constraints || "";
        if (tpl.sections) Object.assign(sections, tpl.sections);
        activeTab = "builder"; manualEditedText = null; draw();
      }));
      body.querySelectorAll("[data-del-tpl]").forEach((btn) => btn.addEventListener("click", async () => {
        const id = Number(btn.getAttribute("data-del-tpl"));
        await api.delete(`/api/handoffs/templates/${id}`); templates = templates.filter((x) => x.id !== id); draw();
      }));
    }
  };

  draw();
}
