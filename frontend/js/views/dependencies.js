/**
 * Dependency Intelligence (DevDesk v3.0) — static manifest parsing, read-only.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { escapeHtml } from "../ui.js";

export async function renderDependencies(root) {
  const data = await api.get("/api/dependencies");
  const projects = data.projects || [];

  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Dependency Intelligence</h1>
        <p class="page-subtitle">Statically parsed dependency manifests &amp; lockfiles across registered projects</p>
      </div>
    </div>

    <div class="notice" style="margin-bottom:14px">${icon("info", 15)}<span>Declared dependencies only — DevDesk never executes manifest code, installs packages, or claims vulnerability coverage.</span></div>

    <div class="list-stack">
      ${projects.map((p) => `
        <div class="card">
          <div class="card-header" style="margin-bottom:8px">
            <h2 class="card-title">${icon("projects", 15)}${escapeHtml(p.project_name)}</h2>
            <div style="display:flex;gap:5px;flex-wrap:wrap">
              ${(p.lockfiles || []).map((lf) => `<span class="badge badge-success mono">${escapeHtml(lf)}</span>`).join("")}
              ${p.manifests.length ? `<span class="badge">${p.manifests.length} manifest(s)</span>` : `<span class="badge">No manifests</span>`}
            </div>
          </div>
          ${p.manifests.length ? p.manifests.map((m) => `
            <div style="margin-bottom:8px">
              <div style="font-size:12px;margin-bottom:4px"><strong class="mono">${escapeHtml(m.file)}</strong> · ${escapeHtml(m.ecosystem)} · ${m.total_count} declared (${m.dev_count} dev)</div>
              ${m.dependencies.length ? `<div style="display:flex;gap:5px;flex-wrap:wrap">${m.dependencies.slice(0, 20).map((d) => `<span class="badge mono">${escapeHtml(d.name)} ${escapeHtml(d.constraint)}</span>`).join("")}${m.dependencies.length > 20 ? `<span class="muted" style="font-size:11px">+${m.dependencies.length - 20} more</span>` : ""}</div>` : ""}
            </div>
          `).join("") : `<div class="muted" style="font-size:12px">No supported dependency manifests found at project root.</div>`}
        </div>
      `).join("") || `<div class="empty-state"><div class="empty-title">No projects registered</div></div>`}
    </div>
  `;
}
