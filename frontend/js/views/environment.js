/**
 * Environment Inspector (DevDesk v3.0) — read-only tool inspection on PATH.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { escapeHtml } from "../ui.js";

export async function renderEnvironment(root) {
  const draw = async (force = false) => {
    root.innerHTML = `<div class="page-header"><div><h1 class="page-title">Environment Inspector</h1><p class="page-subtitle">Inspecting local development tools…</p></div></div>`;
    const data = await api.get(`/api/environment${force ? "?refresh=1" : ""}`);
    const tools = data.tools || [];

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Environment Inspector</h1>
          <p class="page-subtitle">${data.installed_count} of ${data.total_count} tools detected on PATH</p>
        </div>
        <div class="page-actions"><button class="btn btn-sm" type="button" id="envRefreshBtn">${icon("refresh", 13)}Re-inspect</button></div>
      </div>

      <div class="notice" style="margin-bottom:14px">${icon("info", 15)}<span>${escapeHtml(data.note)}</span></div>

      <div class="card" style="padding:0;overflow-x:auto">
        <table class="projects-table" style="border:none">
          <thead><tr><th>Tool</th><th>Status</th><th>Version</th><th>Executable</th></tr></thead>
          <tbody>
            ${tools.map((t) => `
              <tr>
                <td><strong>${escapeHtml(t.name)}</strong></td>
                <td><span class="badge ${t.installed ? "badge-success" : ""}">${t.installed ? "Installed" : "Not found"}</span></td>
                <td class="mono" style="font-size:11.5px">${escapeHtml(t.version || "—")}</td>
                <td class="mono muted" style="font-size:11px;max-width:300px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${escapeHtml(t.path || "—")}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    `;

    root.querySelector("#envRefreshBtn").addEventListener("click", () => draw(true));
  };

  draw(false);
}
