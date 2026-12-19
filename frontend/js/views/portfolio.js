/**
 * Portfolio Studio — transparent readiness checklist & deterministic templates.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { state } from "../state.js";
import { copyText, escapeHtml, toast } from "../ui.js";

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

const TEMPLATE_LABELS = {
  github_description: "GitHub Description",
  readme_outline: "README Outline",
  resume_bullets: "Resume Bullet Points",
  linkedin_post: "LinkedIn Announcement",
  portfolio_description: "Portfolio Description",
  presentation_summary: "Presentation Summary",
};

export async function renderPortfolio(root, initialProjectId) {
  if (!state.projects.length) {
    root.innerHTML = `<div class="page-header"><div><h1 class="page-title">Portfolio Studio</h1></div></div><div class="empty-state"><div class="empty-icon">${icon("briefcase", 20)}</div><div class="empty-title">No projects yet</div><div class="empty-desc">Discover or add a project to prepare portfolio materials.</div></div>`;
    return;
  }

  let pid = Number(initialProjectId) || state.projects[0].id;
  if (!state.projects.some((p) => p.id === pid)) pid = state.projects[0].id;
  let activeTpl = "resume_bullets";

  const draw = async () => {
    const data = await api.get(`/api/projects/${pid}/portfolio`);
    const profile = data.profile;
    const intel = data.intelligence;
    const templates = data.templates;
    const checks = intel.checks || {};
    const checkKeys = Object.keys(CHECK_LABELS);
    const presentCount = checkKeys.filter((k) => checks[k]).length;
    const readinessPct = Math.round((presentCount / checkKeys.length) * 100);

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Portfolio Studio</h1>
          <p class="page-subtitle">Transparent readiness checklists and deterministic copy templates (never invents metrics)</p>
        </div>
        <div class="page-actions">
          <select id="portProjSelect" class="select" style="min-width:190px">${state.projects.map((p) => `<option value="${p.id}" ${p.id === pid ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}</select>
        </div>
      </div>

      <div class="bento-grid">
        <div class="card span-5">
          <div class="card-header"><h2 class="card-title">${icon("check", 15)}Readiness Checklist</h2><span class="badge ${readinessPct >= 80 ? "badge-success" : "badge-accent"}">${presentCount}/${checkKeys.length} (${readinessPct}%)</span></div>
          <div class="progress-track" style="margin-bottom:10px"><div class="progress-fill ${readinessPct >= 80 ? "success" : ""}" style="width:${readinessPct}%"></div></div>
          <div class="list-stack" style="margin-bottom:10px">
            ${Object.entries(CHECK_LABELS).map(([k, lbl]) => `
              <div class="checklist-item">
                <span>${escapeHtml(lbl)}</span>
                <span class="badge ${checks[k] ? "badge-success" : ""}">${checks[k] ? "Present" : "Missing"}</span>
              </div>
            `).join("")}
          </div>
          <p class="field-hint" style="margin:0">${escapeHtml(intel.note)}</p>
        </div>

        <div class="card span-7">
          <div class="card-header"><h2 class="card-title">${icon("edit", 15)}Your Verified Inputs</h2></div>
          <form id="portProfileForm" style="display:flex;flex-direction:column;gap:10px">
            <div class="field"><label class="field-label">Project Objective</label><input id="pfObj" class="input" value="${escapeHtml(profile.objective || "")}" placeholder="What problem does this project solve?" /></div>
            <div class="field"><label class="field-label">Technologies</label><input id="pfTech" class="input" value="${escapeHtml(profile.technologies || "")}" placeholder="${escapeHtml((intel.languages || []).join(", "))}" /></div>
            <div class="field"><label class="field-label">Personal Contribution</label><textarea id="pfContrib" class="textarea" style="min-height:56px">${escapeHtml(profile.contribution || "")}</textarea></div>
            <div class="field"><label class="field-label">Challenges Solved</label><textarea id="pfChal" class="textarea" style="min-height:56px">${escapeHtml(profile.challenges || "")}</textarea></div>
            <div class="field"><label class="field-label">Verified Results (no invented numbers)</label><input id="pfRes" class="input" value="${escapeHtml(profile.results || "")}" /></div>
            <div class="field"><label class="field-label">Project Outcomes</label><input id="pfOut" class="input" value="${escapeHtml(profile.outcomes || "")}" /></div>
            <div style="display:flex;justify-content:flex-end"><button class="btn btn-primary" type="submit">${icon("check", 14)}Save &amp; Regenerate</button></div>
          </form>
        </div>

        <div class="card span-12">
          <div class="card-header">
            <h2 class="card-title">${icon("fileText", 15)}Generated Templates</h2>
            <div style="display:flex;gap:6px">
              <button class="btn btn-sm" type="button" id="portCopyBtn">${icon("copy", 12)}Copy</button>
              <button class="btn btn-sm" type="button" id="portExpBtn">${icon("download", 12)}Export .md</button>
            </div>
          </div>
          <div class="tabs" style="margin-bottom:12px">
            ${Object.entries(TEMPLATE_LABELS).map(([k, lbl]) => `<button class="tab-btn ${activeTpl === k ? "active" : ""}" data-ptpl="${k}">${escapeHtml(lbl)}</button>`).join("")}
          </div>
          <pre id="portTplOut" class="code-block" style="min-height:140px">${escapeHtml(templates[activeTpl] || "")}</pre>
        </div>
      </div>
    `;

    root.querySelector("#portProjSelect").addEventListener("change", (e) => { pid = Number(e.target.value); draw(); });
    root.querySelector("#portProfileForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      await api.patch(`/api/projects/${pid}/portfolio`, {
        objective: root.querySelector("#pfObj").value,
        technologies: root.querySelector("#pfTech").value,
        contribution: root.querySelector("#pfContrib").value,
        challenges: root.querySelector("#pfChal").value,
        results: root.querySelector("#pfRes").value,
        outcomes: root.querySelector("#pfOut").value,
      });
      toast("Portfolio templates updated", "success");
      draw();
    });
    root.querySelectorAll("[data-ptpl]").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeTpl = btn.getAttribute("data-ptpl");
        root.querySelectorAll("[data-ptpl]").forEach((b) => b.classList.toggle("active", b === btn));
        root.querySelector("#portTplOut").textContent = templates[activeTpl] || "";
      });
    });
    root.querySelector("#portCopyBtn").addEventListener("click", () => copyText(templates[activeTpl] || "", "Template copied"));
    root.querySelector("#portExpBtn").addEventListener("click", () => {
      const txt = templates[activeTpl] || "";
      const blob = new Blob([txt], { type: "text/markdown;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = `${data.project.name.toLowerCase().replace(/[^a-z0-9-_]+/g, "-")}-${activeTpl}.md`;
      document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
    });
  };

  draw();
}
