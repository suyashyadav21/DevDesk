/**
 * Developer Knowledge Base (DevDesk v3.0) — searchable, safe Markdown preview.
 */

import { api } from "../api.js";
import { clearDraft, loadDraft, saveDraft } from "../drafts.js";
import { icon } from "../icons.js";
import { state } from "../state.js";
import { closeModal, copyText, escapeHtml, formatRelativeTime, openModal, renderSafeMarkdown, toast } from "../ui.js";

const KB_CATS = ["Technical Note", "Architecture Decision", "Research", "Troubleshooting", "Learning Note", "Documentation", "Instructions"];

export async function renderKnowledge(root) {
  let query = "";
  let category = "";

  const openEditor = (existing) => {
    const isEdit = Boolean(existing);
    openModal({
      title: isEdit ? "Edit Knowledge Entry" : "New Knowledge Entry",
      bodyHtml: `
        <div class="field"><label class="field-label">Title</label><input id="kbTitle" class="input" value="${escapeHtml(existing?.title || "")}" /></div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
          <div class="field"><label class="field-label">Category</label><select id="kbCat" class="select">${KB_CATS.map((c) => `<option value="${c}" ${existing?.category === c ? "selected" : ""}>${c}</option>`).join("")}</select></div>
          <div class="field"><label class="field-label">Project</label><select id="kbProj" class="select"><option value="">Global</option>${state.projects.map((p) => `<option value="${p.id}" ${Number(existing?.project_id) === p.id ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}</select></div>
        </div>
        <div class="field"><label class="field-label">Tags (comma-separated)</label><input id="kbTags" class="input" value="${escapeHtml((existing?.tags || []).join(", "))}" /></div>
        <div class="field"><label class="field-label">Content (Markdown)</label><div id="kbBodyRecover"></div><textarea id="kbBody" class="textarea mono" style="min-height:180px;font-size:12px">${escapeHtml(existing?.content || "")}</textarea></div>
        <label class="check-label"><input id="kbPin" type="checkbox" ${existing?.is_pinned ? "checked" : ""} />Pin entry</label>
      `,
      footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="kbSave">${isEdit ? "Save Changes" : "Create Entry"}</button>`,
      onMount: (m) => {
        const kKey = `knowledge:${existing?.id || "new"}`;
        const kTa = m.querySelector("#kbBody");
        const kRec = loadDraft(kKey);
        if (kRec?.value && kRec.value !== (existing?.content || "")) {
          const recEl = m.querySelector("#kbBodyRecover");
          recEl.innerHTML = `<div class="notice warning" style="margin-bottom:6px;display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:11.5px"><span>Recovered unsaved draft</span><span style="display:flex;gap:6px"><button class="btn btn-sm btn-primary" type="button" id="kbRestore">Restore</button><button class="btn btn-sm" type="button" id="kbDiscard">Discard</button></span></div>`;
          recEl.querySelector("#kbRestore").addEventListener("click", () => { kTa.value = kRec.value; recEl.innerHTML = ""; });
          recEl.querySelector("#kbDiscard").addEventListener("click", () => { clearDraft(kKey); recEl.innerHTML = ""; });
        }
        let kTimer = null;
        kTa.addEventListener("input", () => { clearTimeout(kTimer); kTimer = setTimeout(() => saveDraft(kKey, kTa.value), 400); });
        m.querySelector("#kbSave").addEventListener("click", async () => {
          const payload = {
            title: m.querySelector("#kbTitle").value.trim(),
            category: m.querySelector("#kbCat").value,
            project_id: m.querySelector("#kbProj").value || null,
            tags: m.querySelector("#kbTags").value,
            content: kTa.value,
            is_pinned: m.querySelector("#kbPin").checked,
          };
          if (!payload.title) return;
          if (isEdit) await api.patch(`/api/knowledge/${existing.id}`, payload);
          else await api.post("/api/knowledge", payload);
          clearDraft(kKey);
          closeModal(); toast(isEdit ? "Entry updated" : "Entry created", "success"); draw();
        });
      },
    });
  };

  const draw = async () => {
    const params = new URLSearchParams();
    if (query) params.set("q", query);
    if (category) params.set("category", category);
    const data = await api.get(`/api/knowledge?${params.toString()}`);
    const entries = data.entries || [];

    root.innerHTML = `
      <div class="page-header">
        <div><h1 class="page-title">Knowledge Base</h1><p class="page-subtitle">Architecture decisions, troubleshooting guides &amp; technical notes</p></div>
        <div class="page-actions"><button class="btn btn-primary btn-sm" type="button" id="kbNewBtn">${icon("plus", 13)}New Entry</button></div>
      </div>

      <div class="toolbar">
        <div class="toolbar-group">
          <div class="search-wrap" style="width:280px">${icon("search", 14)}<input id="kbSearch" class="input" type="search" placeholder="Search knowledge base…" value="${escapeHtml(query)}" /></div>
          <select id="kbCatFilter" class="select" style="width:180px"><option value="">All categories</option>${KB_CATS.map((c) => `<option value="${c}" ${category === c ? "selected" : ""}>${c}</option>`).join("")}</select>
        </div>
      </div>

      ${entries.length ? `
        <div class="list-stack">
          ${entries.map((e) => `
            <div class="card">
              <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;margin-bottom:8px">
                <div>
                  <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                    ${e.is_pinned ? icon("pin", 12, "muted") : ""}
                    <strong>${escapeHtml(e.title)}</strong>
                    <span class="badge">${escapeHtml(e.category)}</span>
                    ${e.project_name ? `<span class="badge badge-accent">${escapeHtml(e.project_name)}</span>` : ""}
                  </div>
                  <div class="muted" style="font-size:11px;margin-top:2px">Updated ${escapeHtml(formatRelativeTime(e.updated_at))}${(e.tags || []).length ? ` · ${e.tags.map((t) => `#${escapeHtml(t)}`).join(" ")}` : ""}</div>
                </div>
                <div style="display:flex;gap:4px">
                  <button class="btn btn-ghost btn-sm" type="button" data-kb-copy="${e.id}">${icon("copy", 12)}</button>
                  <button class="btn btn-ghost btn-sm" type="button" data-kb-edit="${e.id}">${icon("edit", 12)}</button>
                  <button class="fav-btn" type="button" data-kb-del="${e.id}">${icon("trash", 13)}</button>
                </div>
              </div>
              <div class="secondary" style="font-size:12.5px;line-height:1.55">${renderSafeMarkdown((e.content || "").slice(0, 600))}</div>
            </div>
          `).join("")}
        </div>
      ` : `<div class="empty-state"><div class="empty-icon">${icon("fileText", 20)}</div><div class="empty-title">No knowledge entries yet</div><div class="empty-desc">Capture architecture decisions, research, and reusable guides locally.</div></div>`}
    `;

    root.querySelector("#kbNewBtn").addEventListener("click", () => openEditor(null));
    root.querySelector("#kbSearch").addEventListener("input", (e) => { query = e.target.value; draw(); });
    root.querySelector("#kbCatFilter").addEventListener("change", (e) => { category = e.target.value; draw(); });
    root.querySelectorAll("[data-kb-copy]").forEach((b) => b.addEventListener("click", () => { const it = entries.find((x) => x.id === Number(b.getAttribute("data-kb-copy"))); if (it) copyText(it.content || "", "Entry copied"); }));
    root.querySelectorAll("[data-kb-edit]").forEach((b) => b.addEventListener("click", () => { const it = entries.find((x) => x.id === Number(b.getAttribute("data-kb-edit"))); if (it) openEditor(it); }));
    root.querySelectorAll("[data-kb-del]").forEach((b) => b.addEventListener("click", async () => { await api.delete(`/api/knowledge/${b.getAttribute("data-kb-del")}`); draw(); }));
  };

  draw();
}
