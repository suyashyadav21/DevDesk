/**
 * Portfolio Studio Pro (DevDesk v3.5.0)
 * 12 deterministic offline document templates, split-pane Markdown editor
 * & safe live preview, persistent drafts, transparent readiness checklist.
 */

import { api } from "../api.js";
import { clearDraft, loadDraft, saveDraft } from "../drafts.js";
import { icon } from "../icons.js";
import { state } from "../state.js";
import { closeModal, copyText, escapeHtml, formatRelativeTime, openModal, renderSafeMarkdown, toast } from "../ui.js";

const CHECK_LABELS = {
  readme: "README present",
  license: "LICENSE present",
  install_docs: "Installation instructions",
  usage_docs: "Usage documentation",
  tests_dir: "Tests directory present",
  screenshots: "Screenshots present",
  description: "Project description",
  git_remote: "Git remote configured",
  recent_commits: "Recent commits present",
};

export async function renderPortfolio(root, initialProjectId) {
  if (!state.projects.length) {
    root.innerHTML = `<div class="page-header"><div><h1 class="page-title">Portfolio Studio Pro</h1></div></div><div class="empty-state"><div class="empty-title">No projects yet</div></div>`;
    return;
  }

  let pid = Number(initialProjectId) || state.projects[0].id;
  if (!state.projects.some((p) => p.id === pid)) pid = state.projects[0].id;
  let activeTab = "studio"; // studio | drafts | readiness
  let docType = "github_readme";
  let previewMode = "split"; // split | raw | preview
  let editorContent = "";
  let activeDraftId = null;
  let docTypes = [];
  let draftSaveTimer = null;
  const draftKey = () => `portfolio:${pid}:${docType}`;

  const draw = async () => {
    const [portData, draftData] = await Promise.all([
      api.get(`/api/projects/${pid}/portfolio`),
      api.get(`/api/studio/drafts?project_id=${pid}`),
    ]);
    docTypes = draftData.doc_types || [];
    const drafts = draftData.drafts || [];
    const intel = portData.intelligence || {};
    const checks = intel.checks || {};
    const checkKeys = Object.keys(CHECK_LABELS);
    const presentCount = checkKeys.filter((k) => checks[k]).length;
    const readinessPct = Math.round((presentCount / checkKeys.length) * 100);

    if (!editorContent) {
      const gen = await api.post("/api/studio/generate", { project_id: pid, doc_type: docType });
      editorContent = gen.content_markdown || "";
    }

    const chars = editorContent.length;
    const approxTok = Math.max(0, Math.round(chars / 4));

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Portfolio Studio Pro</h1>
          <p class="page-subtitle">12 deterministic offline document templates — never invents metrics or achievements</p>
        </div>
        <div class="page-actions">
          <select id="psProjSel" class="select" style="min-width:170px">${state.projects.map((p) => `<option value="${p.id}" ${p.id === pid ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}</select>
          <button class="btn btn-sm" type="button" id="psCopyBtn">${icon("copy", 12)}Copy</button>
          <button class="btn btn-sm" type="button" id="psExportBtn">${icon("download", 12)}Export .md</button>
          <button class="btn btn-sm btn-primary" type="button" id="psSaveDraftBtn">${icon("plus", 12)}Save Draft</button>
        </div>
      </div>

      <div class="tabs">
        <button class="tab-btn ${activeTab === "studio" ? "active" : ""}" data-pstab="studio">Document Studio</button>
        <button class="tab-btn ${activeTab === "drafts" ? "active" : ""}" data-pstab="drafts">Saved Drafts (${drafts.length})</button>
        <button class="tab-btn ${activeTab === "readiness" ? "active" : ""}" data-pstab="readiness">Readiness (${readinessPct}%)</button>
      </div>

      <div id="psBody"></div>
    `;

    root.querySelector("#psProjSel").addEventListener("change", (e) => { pid = Number(e.target.value); editorContent = ""; activeDraftId = null; draw(); });
    root.querySelectorAll("[data-pstab]").forEach((b) => b.addEventListener("click", () => { activeTab = b.getAttribute("data-pstab"); draw(); }));
    root.querySelector("#psCopyBtn").addEventListener("click", () => copyText(editorContent, "Document copied"));
    root.querySelector("#psExportBtn").addEventListener("click", () => {
      const blob = new Blob([editorContent], { type: "text/markdown;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = `${portData.project.name.toLowerCase().replace(/[^a-z0-9-_]+/g, "-")}-${docType}.md`;
      document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
    });
    root.querySelector("#psSaveDraftBtn").addEventListener("click", () => {
      const defaultTitle = `${portData.project.name} — ${(docTypes.find((d) => d.id === docType) || {}).label || docType}`;
      openModal({
        title: activeDraftId ? "Save Draft Copy / Update" : "Save Portfolio Draft",
        bodyHtml: `<div class="field"><label class="field-label">Draft Title</label><input id="sdTitle" class="input" value="${escapeHtml(defaultTitle)}" /></div>`,
        footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="sdSaveGo">Save Draft</button>`,
        onMount: (m) => m.querySelector("#sdSaveGo").addEventListener("click", async () => {
          const title = m.querySelector("#sdTitle").value.trim() || defaultTitle;
          const res = await api.post("/api/studio/drafts", { project_id: pid, doc_type: docType, title, content_markdown: editorContent });
          activeDraftId = res.draft.id;
          clearDraft(draftKey());
          closeModal(); toast("Draft saved", "success"); draw();
        }),
      });
    });

    const body = root.querySelector("#psBody");
    if (activeTab === "studio") {
      const recovered = loadDraft(draftKey());
      const showRecovery = recovered && recovered.value && recovered.value !== editorContent;
      body.innerHTML = `
        ${showRecovery ? `<div class="notice warning" id="psRecoverBanner" style="margin-bottom:10px;display:flex;justify-content:space-between;align-items:center;gap:10px"><span><strong>Recovered unsaved draft</strong> from ${escapeHtml(new Date(recovered.saved_at).toLocaleString())}.</span><span style="display:flex;gap:6px"><button class="btn btn-sm btn-primary" type="button" id="psRestoreDraftBtn">Restore</button><button class="btn btn-sm" type="button" id="psDiscardDraftBtn">Discard</button></span></div>` : ""}
        <div class="toolbar" style="margin-bottom:10px">
          <div class="toolbar-group">
            <select id="psDocSel" class="select" style="min-width:230px">${docTypes.map((d) => `<option value="${escapeHtml(d.id)}" ${d.id === docType ? "selected" : ""}>${escapeHtml(d.label)}</option>`).join("")}</select>
            <button class="btn btn-sm" type="button" id="psRegenBtn">${icon("refresh", 12)}Regenerate Template</button>
          </div>
          <div class="toolbar-group">
            <span class="badge" id="psCharStat">${chars.toLocaleString()} chars</span>
            <span class="badge badge-accent" id="psTokStat">~${approxTok.toLocaleString()} tok</span>
            <div class="segmented">
              <button class="seg-btn ${previewMode === "split" ? "active" : ""}" data-pm="split">Split</button>
              <button class="seg-btn ${previewMode === "raw" ? "active" : ""}" data-pm="raw">Edit</button>
              <button class="seg-btn ${previewMode === "preview" ? "active" : ""}" data-pm="preview">Preview</button>
            </div>
          </div>
        </div>
        <div style="display:grid;grid-template-columns:${previewMode === "split" ? "1fr 1fr" : "1fr"};gap:12px">
          ${previewMode !== "preview" ? `<textarea id="psEditor" class="ctx-preview" style="width:100%;min-height:460px;resize:vertical;line-height:1.5">${escapeHtml(editorContent)}</textarea>` : ""}
          ${previewMode !== "raw" ? `<div id="psPreview" class="ctx-preview" style="font-family:var(--font-sans);white-space:normal;min-height:460px;max-height:70vh;overflow:auto;padding:16px 20px">${renderSafeMarkdown(editorContent)}</div>` : ""}
        </div>
      `;
      body.querySelector("#psRestoreDraftBtn")?.addEventListener("click", () => {
        const rec = loadDraft(draftKey());
        if (rec?.value) editorContent = rec.value;
        toast("Recovery draft restored", "info");
        draw();
      });
      body.querySelector("#psDiscardDraftBtn")?.addEventListener("click", () => {
        clearDraft(draftKey());
        toast("Recovery draft discarded", "info");
        draw();
      });
      body.querySelector("#psDocSel").addEventListener("change", async (e) => {
        docType = e.target.value; activeDraftId = null;
        const gen = await api.post("/api/studio/generate", { project_id: pid, doc_type: docType });
        editorContent = gen.content_markdown || "";
        draw();
      });
      body.querySelector("#psRegenBtn").addEventListener("click", async () => {
        if (editorContent && loadDraft(draftKey())?.value && !window.confirm("Regenerating will replace your current editor content. Continue?")) return;
        const gen = await api.post("/api/studio/generate", { project_id: pid, doc_type: docType });
        editorContent = gen.content_markdown || "";
        clearDraft(draftKey());
        toast("Template regenerated", "info");
        draw();
      });
      body.querySelectorAll("[data-pm]").forEach((b) => b.addEventListener("click", () => { previewMode = b.getAttribute("data-pm"); draw(); }));
      body.querySelector("#psEditor")?.addEventListener("input", (e) => {
        editorContent = e.target.value;
        const pv = body.querySelector("#psPreview");
        if (pv) pv.innerHTML = renderSafeMarkdown(editorContent);
        body.querySelector("#psCharStat").textContent = `${editorContent.length.toLocaleString()} chars`;
        body.querySelector("#psTokStat").textContent = `~${Math.max(0, Math.round(editorContent.length / 4)).toLocaleString()} tok`;
        clearTimeout(draftSaveTimer);
        draftSaveTimer = setTimeout(() => saveDraft(draftKey(), editorContent), 450);
      });
    } else if (activeTab === "drafts") {
      body.innerHTML = drafts.length ? `<div class="list-stack">${drafts.map((d) => `
        <div class="list-row">
          <div class="list-row-main">
            <div class="list-row-title"><strong>${escapeHtml(d.title)}</strong> <span class="badge">${escapeHtml(d.doc_type)}</span></div>
            <div class="list-row-sub">Updated ${escapeHtml(formatRelativeTime(d.updated_at))} · ${d.content_markdown.length.toLocaleString()} chars</div>
          </div>
          <div style="display:flex;gap:6px">
            <button class="btn btn-sm btn-primary" type="button" data-dr-open="${d.id}">Open</button>
            <button class="fav-btn" type="button" data-dr-del="${d.id}">${icon("trash", 13)}</button>
          </div>
        </div>
      `).join("")}</div>` : `<div class="empty-state"><div class="empty-title">No saved drafts for this project</div></div>`;
      body.querySelectorAll("[data-dr-open]").forEach((b) => b.addEventListener("click", () => {
        const dr = drafts.find((x) => x.id === Number(b.getAttribute("data-dr-open")));
        if (!dr) return;
        activeDraftId = dr.id; docType = dr.doc_type; editorContent = dr.content_markdown; activeTab = "studio"; draw();
      }));
      body.querySelectorAll("[data-dr-del]").forEach((b) => b.addEventListener("click", async () => { await api.delete(`/api/studio/drafts/${b.getAttribute("data-dr-del")}`); draw(); }));
    } else {
      body.innerHTML = `
        <div class="card">
          <div class="card-header"><h2 class="card-title">${icon("check", 15)}Readiness Checklist</h2><span class="badge ${readinessPct >= 80 ? "badge-success" : "badge-accent"}">${presentCount}/${checkKeys.length} (${readinessPct}%)</span></div>
          <div class="progress-track" style="margin-bottom:12px"><div class="progress-fill ${readinessPct >= 80 ? "success" : ""}" style="width:${readinessPct}%"></div></div>
          <div class="list-stack">${Object.entries(CHECK_LABELS).map(([k, lbl]) => `<div class="checklist-item"><span>${escapeHtml(lbl)}</span><span class="badge ${checks[k] ? "badge-success" : ""}">${checks[k] ? "Present" : "Missing"}</span></div>`).join("")}</div>
          <p class="field-hint" style="margin:10px 0 0">${escapeHtml(intel.note || "Presence of files does not guarantee quality or passing tests.")}</p>
        </div>
      `;
    }
  };

  draw();
}
