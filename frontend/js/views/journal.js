/**
 * Development Journal (DevDesk v3.0) — daily log, deterministic weekly summary, export.
 */

import { api } from "../api.js";
import { clearDraft, loadDraft, saveDraft } from "../drafts.js";
import { icon } from "../icons.js";
import { state } from "../state.js";
import { closeModal, copyText, escapeHtml, openModal, toast } from "../ui.js";

export async function renderJournal(root) {
  let query = "";

  const draw = async () => {
    const data = await api.get(`/api/journal${query ? `?q=${encodeURIComponent(query)}` : ""}`);
    const entries = data.entries || [];
    const weekly = data.weekly || { entry_count: 0, projects: [], markdown: "" };

    root.innerHTML = `
      <div class="page-header">
        <div><h1 class="page-title">Development Journal</h1><p class="page-subtitle">Daily engineering logs &amp; deterministic weekly progress summaries</p></div>
        <div class="page-actions">
          <button class="btn btn-sm" type="button" id="jrnCopyWeekBtn">${icon("copy", 13)}Copy Weekly Summary</button>
          <button class="btn btn-primary btn-sm" type="button" id="jrnNewBtn">${icon("plus", 13)}New Entry</button>
        </div>
      </div>

      <div class="bento-grid" style="margin-bottom:14px">
        <div class="card span-12">
          <div class="card-header"><h2 class="card-title">${icon("flag", 15)}Last 7 Days Summary</h2><span class="badge">${weekly.entry_count} entr${weekly.entry_count === 1 ? "y" : "ies"}</span></div>
          <pre class="code-block" style="max-height:140px;overflow:auto">${escapeHtml(weekly.markdown || "No entries in the last 7 days.")}</pre>
        </div>
      </div>

      <div class="toolbar">
        <div class="search-wrap" style="width:280px">${icon("search", 14)}<input id="jrnSearch" class="input" type="search" placeholder="Search journal…" value="${escapeHtml(query)}" /></div>
      </div>

      ${entries.length ? `<div class="list-stack">${entries.map((e) => `
        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
            <div style="display:flex;gap:6px;align-items:center">
              <strong class="mono">${escapeHtml(e.entry_date)}</strong>
              ${e.project_name ? `<span class="badge badge-accent">${escapeHtml(e.project_name)}</span>` : ""}
              ${(e.tags || []).map((t) => `<span class="badge">#${escapeHtml(t)}</span>`).join("")}
            </div>
            <button class="fav-btn" type="button" data-jrn-del="${e.id}">${icon("trash", 13)}</button>
          </div>
          <div style="font-size:12.5px;display:flex;flex-direction:column;gap:4px">
            ${e.work_completed ? `<div><strong>Completed:</strong> ${escapeHtml(e.work_completed)}</div>` : ""}
            ${e.challenges ? `<div><strong>Challenges:</strong> ${escapeHtml(e.challenges)}</div>` : ""}
            ${e.bugs_solved ? `<div><strong>Bugs solved:</strong> ${escapeHtml(e.bugs_solved)}</div>` : ""}
            ${e.lessons_learned ? `<div><strong>Lessons:</strong> ${escapeHtml(e.lessons_learned)}</div>` : ""}
            ${e.next_steps ? `<div><strong>Next steps:</strong> ${escapeHtml(e.next_steps)}</div>` : ""}
          </div>
        </div>
      `).join("")}</div>` : `<div class="empty-state"><div class="empty-title">No journal entries yet</div><div class="empty-desc">Log your completed work, bugs solved, and lessons learned daily.</div></div>`}
    `;

    root.querySelector("#jrnCopyWeekBtn").addEventListener("click", () => copyText(weekly.markdown || "", "Weekly summary copied"));
    root.querySelector("#jrnSearch").addEventListener("input", (e) => { query = e.target.value; draw(); });
    root.querySelector("#jrnNewBtn").addEventListener("click", () => {
      const today = new Date().toLocaleDateString("en-CA");
      openModal({
        title: "New Journal Entry",
        bodyHtml: `
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
            <div class="field"><label class="field-label">Date</label><input id="jeDate" class="input" type="date" value="${today}" /></div>
            <div class="field"><label class="field-label">Project</label><select id="jeProj" class="select"><option value="">General</option>${state.projects.map((p) => `<option value="${p.id}">${escapeHtml(p.name)}</option>`).join("")}</select></div>
          </div>
          <div class="field"><label class="field-label">Work Completed</label><div id="jeDoneRecover"></div><textarea id="jeDone" class="textarea" style="min-height:60px"></textarea></div>
          <div class="field"><label class="field-label">Challenges / Bugs Solved</label><input id="jeBugs" class="input" /></div>
          <div class="field"><label class="field-label">Lessons Learned</label><input id="jeLessons" class="input" /></div>
          <div class="field"><label class="field-label">Next Steps</label><input id="jeNext" class="input" /></div>
          <div class="field"><label class="field-label">Tags</label><input id="jeTags" class="input" placeholder="release, bugfix" /></div>
        `,
        footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="jeSave">Save Entry</button>`,
        onMount: (m) => {
          const jKey = `journal:${today}`;
          const jTa = m.querySelector("#jeDone");
          const jRec = loadDraft(jKey);
          if (jRec?.value) {
            const recEl = m.querySelector("#jeDoneRecover");
            recEl.innerHTML = `<div class="notice warning" style="margin-bottom:6px;display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:11.5px"><span>Recovered journal draft</span><span style="display:flex;gap:6px"><button class="btn btn-sm btn-primary" type="button" id="jeRestore">Restore</button><button class="btn btn-sm" type="button" id="jeDiscard">Discard</button></span></div>`;
            recEl.querySelector("#jeRestore").addEventListener("click", () => { jTa.value = jRec.value; recEl.innerHTML = ""; });
            recEl.querySelector("#jeDiscard").addEventListener("click", () => { clearDraft(jKey); recEl.innerHTML = ""; });
          }
          let jTimer = null;
          jTa.addEventListener("input", () => { clearTimeout(jTimer); jTimer = setTimeout(() => saveDraft(jKey, jTa.value), 400); });
          m.querySelector("#jeSave").addEventListener("click", async () => {
            await api.post("/api/journal", {
              entry_date: m.querySelector("#jeDate").value, project_id: m.querySelector("#jeProj").value || null,
              work_completed: jTa.value, bugs_solved: m.querySelector("#jeBugs").value,
              lessons_learned: m.querySelector("#jeLessons").value, next_steps: m.querySelector("#jeNext").value,
              tags: m.querySelector("#jeTags").value,
            });
            clearDraft(jKey);
            closeModal(); toast("Journal entry saved", "success"); draw();
          });
        },
      });
    });
    root.querySelectorAll("[data-jrn-del]").forEach((b) => b.addEventListener("click", async () => { await api.delete(`/api/journal/${b.getAttribute("data-jrn-del")}`); draw(); }));
  };

  draw();
}
