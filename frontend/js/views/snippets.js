/**
 * Developer Snippet Vault (DevDesk v3.0) — copy-only code snippet library.
 * Lightweight safe local syntax highlighting (never executes code).
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { state } from "../state.js";
import { closeModal, copyText, escapeHtml, openModal, toast } from "../ui.js";

const LANGS = ["python", "javascript", "typescript", "rust", "kotlin", "dart", "sql", "powershell", "bash", "html", "css", "json", "yaml", "markdown"];

function highlightCodeSafe(code) {
  let out = escapeHtml(code || "");
  out = out.replace(/(\/\/[^\n]*|#[^\n]*)/g, '<span style="color:var(--text-muted)">$1</span>');
  out = out.replace(/(&quot;[^&]*&quot;|&#39;[^&]*&#39;)/g, '<span style="color:var(--success)">$1</span>');
  out = out.replace(/\b(def|class|return|import|from|const|let|var|function|async|await|fn|pub|struct|if|else|for|while|try|except|SELECT|FROM|WHERE|INSERT|UPDATE|DELETE)\b/g, '<span style="color:var(--accent)">$1</span>');
  return out
    .split("\n")
    .map((line) => `<span class="code-line">${line || " "}</span>`)
    .join("");
}

export async function renderSnippets(root) {
  let query = "";
  let language = "";

  const openEditor = (existing) => {
    const isEdit = Boolean(existing);
    openModal({
      title: isEdit ? "Edit Snippet" : "New Code Snippet",
      bodyHtml: `
        <div class="field"><label class="field-label">Title</label><input id="snTitle" class="input" value="${escapeHtml(existing?.title || "")}" /></div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
          <div class="field"><label class="field-label">Language</label><select id="snLang" class="select">${LANGS.map((l) => `<option value="${l}" ${existing?.language === l ? "selected" : ""}>${l}</option>`).join("")}</select></div>
          <div class="field"><label class="field-label">Project</label><select id="snProj" class="select"><option value="">Global</option>${state.projects.map((p) => `<option value="${p.id}" ${Number(existing?.project_id) === p.id ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}</select></div>
        </div>
        <div class="field"><label class="field-label">Description</label><input id="snDesc" class="input" value="${escapeHtml(existing?.description || "")}" /></div>
        <div class="field"><label class="field-label">Tags (comma-separated)</label><input id="snTags" class="input" value="${escapeHtml((existing?.tags || []).join(", "))}" /></div>
        <div class="field"><label class="field-label">Code (copy-only)</label><textarea id="snCode" class="textarea mono" style="min-height:170px;font-size:12px">${escapeHtml(existing?.code || "")}</textarea></div>
      `,
      footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="snSave">${isEdit ? "Save" : "Create Snippet"}</button>`,
      onMount: (m) => m.querySelector("#snSave").addEventListener("click", async () => {
        const payload = { title: m.querySelector("#snTitle").value.trim(), language: m.querySelector("#snLang").value, project_id: m.querySelector("#snProj").value || null, description: m.querySelector("#snDesc").value.trim(), tags: m.querySelector("#snTags").value, code: m.querySelector("#snCode").value };
        if (!payload.title || !payload.code) return;
        if (isEdit) await api.patch(`/api/snippets/${existing.id}`, payload);
        else await api.post("/api/snippets", payload);
        closeModal(); toast("Snippet saved", "success"); draw();
      }),
    });
  };

  const draw = async () => {
    const params = new URLSearchParams();
    if (query) params.set("q", query);
    if (language) params.set("language", language);
    const data = await api.get(`/api/snippets?${params.toString()}`);
    const snippets = data.snippets || [];

    root.innerHTML = `
      <div class="page-header">
        <div><h1 class="page-title">Snippet Vault</h1><p class="page-subtitle">Copy-only code snippets with lightweight local syntax highlighting</p></div>
        <div class="page-actions"><button class="btn btn-primary btn-sm" type="button" id="snNewBtn">${icon("plus", 13)}New Snippet</button></div>
      </div>

      <div class="toolbar">
        <div class="toolbar-group">
          <div class="search-wrap" style="width:260px">${icon("search", 14)}<input id="snSearch" class="input" type="search" placeholder="Search snippets…" value="${escapeHtml(query)}" /></div>
          <select id="snLangFilter" class="select" style="width:150px"><option value="">All languages</option>${LANGS.map((l) => `<option value="${l}" ${language === l ? "selected" : ""}>${l}</option>`).join("")}</select>
        </div>
      </div>

      ${snippets.length ? `
        <div class="commands-grid">
          ${snippets.map((s) => `
            <div class="command-card">
              <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px">
                <div><strong>${escapeHtml(s.title)}</strong> <span class="badge">${escapeHtml(s.language)}</span>${s.description ? `<div class="muted" style="font-size:11.5px;margin-top:2px">${escapeHtml(s.description)}</div>` : ""}</div>
                <div style="display:flex;gap:2px">
                  <button class="fav-btn ${s.is_favorite ? "active" : ""}" type="button" data-sn-fav="${s.id}">${icon(s.is_favorite ? "starFill" : "star", 13)}</button>
                  <button class="fav-btn" type="button" data-sn-edit="${s.id}">${icon("edit", 13)}</button>
                  <button class="fav-btn" type="button" data-sn-del="${s.id}">${icon("trash", 13)}</button>
                </div>
              </div>
              <pre class="code-block code-lined" style="max-height:200px;overflow:auto">${highlightCodeSafe(s.code)}</pre>
              <div style="display:flex;justify-content:flex-end"><button class="btn btn-sm" type="button" data-sn-copy="${s.id}">${icon("copy", 12)}Copy snippet</button></div>
            </div>
          `).join("")}
        </div>
      ` : `<div class="empty-state"><div class="empty-icon">${icon("terminal", 20)}</div><div class="empty-title">No snippets yet</div><div class="empty-desc">Save reusable code patterns safely with local syntax highlighting.</div></div>`}
    `;

    root.querySelector("#snNewBtn").addEventListener("click", () => openEditor(null));
    root.querySelector("#snSearch").addEventListener("input", (e) => { query = e.target.value; draw(); });
    root.querySelector("#snLangFilter").addEventListener("change", (e) => { language = e.target.value; draw(); });
    root.querySelectorAll("[data-sn-copy]").forEach((b) => b.addEventListener("click", () => { const it = snippets.find((x) => x.id === Number(b.getAttribute("data-sn-copy"))); if (it) copyText(it.code, "Snippet copied"); }));
    root.querySelectorAll("[data-sn-fav]").forEach((b) => b.addEventListener("click", async () => { const it = snippets.find((x) => x.id === Number(b.getAttribute("data-sn-fav"))); if (it) { await api.patch(`/api/snippets/${it.id}`, { is_favorite: !it.is_favorite }); draw(); } }));
    root.querySelectorAll("[data-sn-edit]").forEach((b) => b.addEventListener("click", () => { const it = snippets.find((x) => x.id === Number(b.getAttribute("data-sn-edit"))); if (it) openEditor(it); }));
    root.querySelectorAll("[data-sn-del]").forEach((b) => b.addEventListener("click", async () => { await api.delete(`/api/snippets/${b.getAttribute("data-sn-del")}`); draw(); }));
  };

  draw();
}
