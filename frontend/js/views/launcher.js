/**
 * Safe Workspace Launcher (DevDesk v3.0) — allowlisted local components only.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { state } from "../state.js";
import { closeModal, escapeHtml, formatRelativeTime, openModal, toast } from "../ui.js";

export async function renderLauncher(root) {
  const draw = async () => {
    const data = await api.get("/api/workspaces");
    const workspaces = data.workspaces || [];
    const editors = data.editors || [];

    root.innerHTML = `
      <div class="page-header">
        <div><h1 class="page-title">Workspace Launcher</h1><p class="page-subtitle">Launch validated Explorer, PowerShell &amp; detected editor components safely</p></div>
        <div class="page-actions"><button class="btn btn-primary btn-sm" type="button" id="wsNewBtn">${icon("plus", 13)}New Profile</button></div>
      </div>

      <div class="notice" style="margin-bottom:14px">
        ${icon("info", 15)}
        <span>Detected editors: ${editors.length ? editors.map((e) => `<strong>${escapeHtml(e.name)}</strong>`).join(", ") : "None detected"}. Only allowlisted executables are launched — never arbitrary scripts or builds.</span>
      </div>

      ${workspaces.length ? `
        <div class="projects-grid">
          ${workspaces.map((w) => `
            <div class="card" style="display:flex;flex-direction:column;gap:10px">
              <div style="display:flex;justify-content:space-between;align-items:flex-start">
                <div><strong>${escapeHtml(w.name)}</strong><div class="mono muted" style="font-size:11px">${escapeHtml(w.project_name)}</div></div>
                <button class="fav-btn" type="button" data-ws-del="${w.id}">${icon("trash", 13)}</button>
              </div>
              <div style="display:flex;gap:5px;flex-wrap:wrap">
                ${w.open_explorer ? `<span class="badge">Explorer</span>` : ""}
                ${w.open_powershell ? `<span class="badge">PowerShell</span>` : ""}
                ${w.open_editor ? `<span class="badge badge-accent">Editor</span>` : ""}
              </div>
              <div style="display:flex;justify-content:space-between;align-items:center;margin-top:auto">
                <span class="muted" style="font-size:11px">${w.last_launched_at ? `Launched ${escapeHtml(formatRelativeTime(w.last_launched_at))}` : "Never launched"}</span>
                <button class="btn btn-sm btn-primary" type="button" data-ws-launch="${w.id}">${icon("play", 12)}Launch</button>
              </div>
            </div>
          `).join("")}
        </div>
      ` : `<div class="empty-state"><div class="empty-title">No workspace profiles yet</div><div class="empty-desc">Create a launch profile to open a project's folder, terminal, and editor together.</div></div>`}
    `;

    root.querySelector("#wsNewBtn").addEventListener("click", () => {
      if (!state.projects.length) { toast("Add a project first", "warning"); return; }
      openModal({
        title: "Create Workspace Profile",
        bodyHtml: `
          <div class="field"><label class="field-label">Profile Name</label><input id="wnName" class="input" placeholder="e.g., DevDesk Coding" /></div>
          <div class="field"><label class="field-label">Project</label><select id="wnProj" class="select">${state.projects.map((p) => `<option value="${p.id}">${escapeHtml(p.name)}</option>`).join("")}</select></div>
          <label class="check-label"><input id="wnExp" type="checkbox" checked />Open in File Explorer</label>
          <label class="check-label"><input id="wnPs" type="checkbox" />Open PowerShell in project directory</label>
          <label class="check-label"><input id="wnEd" type="checkbox" checked />Open in detected editor</label>
        `,
        footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="wnSave">Create</button>`,
        onMount: (m) => m.querySelector("#wnSave").addEventListener("click", async () => {
          const name = m.querySelector("#wnName").value.trim() || "Workspace";
          await api.post("/api/workspaces", {
            name, project_id: Number(m.querySelector("#wnProj").value),
            open_explorer: m.querySelector("#wnExp").checked,
            open_powershell: m.querySelector("#wnPs").checked,
            open_editor: m.querySelector("#wnEd").checked,
          });
          closeModal(); toast("Workspace profile created", "success"); draw();
        }),
      });
    });

    root.querySelectorAll("[data-ws-launch]").forEach((b) => b.addEventListener("click", async () => {
      try {
        const res = await api.post(`/api/workspaces/${b.getAttribute("data-ws-launch")}/launch`, {});
        toast(`Launched: ${(res.launched || []).join(", ") || "none"}`, res.errors?.length ? "warning" : "success");
        draw();
      } catch (err) { toast(err.message, "error"); }
    }));
    root.querySelectorAll("[data-ws-del]").forEach((b) => b.addEventListener("click", async () => { await api.delete(`/api/workspaces/${b.getAttribute("data-ws-del")}`); draw(); }));
  };

  draw();
}
