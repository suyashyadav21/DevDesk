/**
 * AI Context Generator view — live structured Markdown with sensitive-file exclusions.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { state } from "../state.js";
import { copyText, escapeHtml, toast } from "../ui.js";

const SECTION_DEFS = [
  { key: "overview", label: "Project overview" },
  { key: "stack", label: "Technology stack" },
  { key: "git_branch", label: "Git branch & tracking" },
  { key: "recent_commits", label: "Recent commits" },
  { key: "working_tree", label: "Working tree summary" },
  { key: "directory_tree", label: "Filtered directory structure" },
  { key: "next_steps", label: "Next steps" },
  { key: "pending_tasks", label: "Pending tasks" },
  { key: "notes", label: "Project notes" },
  { key: "readme_excerpt", label: "Optional README excerpt" },
];

export async function renderAiContext(root, initialProjectId) {
  if (!state.projects.length) {
    root.innerHTML = `
      <div class="page-header"><div><h1 class="page-title">AI Context</h1><p class="page-subtitle">Generate structured Markdown briefs for external AI tools</p></div></div>
      <div class="empty-state">
        <div class="empty-icon">${icon("sparkles", 20)}</div>
        <div class="empty-title">No projects available</div>
        <div class="empty-desc">Discover or add a project first to generate AI context.</div>
      </div>
    `;
    return;
  }

  let selectedPid = Number(initialProjectId) || state.projects[0].id;
  if (!state.projects.some((p) => p.id === selectedPid)) selectedPid = state.projects[0].id;

  const sections = {
    overview: true,
    stack: true,
    git_branch: true,
    recent_commits: true,
    working_tree: true,
    directory_tree: true,
    next_steps: true,
    pending_tasks: true,
    notes: true,
    readme_excerpt: false,
  };
  let maxChars = 12000;
  let lastResult = null;

  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">AI Context Generator</h1>
        <p class="page-subtitle">Structured Markdown for ChatGPT, Gemini, Antigravity, or Hermes</p>
      </div>
      <div class="page-actions">
        <button class="btn" type="button" id="ctxExportBtn">${icon("download", 14)}Export .md</button>
        <button class="btn btn-primary" type="button" id="ctxCopyBtn">${icon("copy", 14)}Copy Markdown</button>
      </div>
    </div>

    <div class="notice warning" style="margin-bottom:16px">
      ${icon("alert", 15)}
      <span><strong>Review before sharing.</strong> Always inspect generated context before pasting it into any external AI service. Automatic exclusions skip <code>.env*</code>, credentials, keys, tokens, <code>.git</code>, <code>node_modules</code>, <code>.venv</code>, <code>build</code>, <code>dist</code>, and binary files. Arbitrary source file contents are never included.</span>
    </div>

    <div class="ctx-layout">
      <div class="card">
        <div class="field" style="margin-bottom:14px">
          <label class="field-label" for="ctxProject">Project</label>
          <select id="ctxProject" class="select">
            ${state.projects.map((p) => `<option value="${p.id}" ${p.id === selectedPid ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}
          </select>
        </div>

        <div class="field" style="margin-bottom:16px">
          <label class="field-label" for="ctxLimit">Size limit (characters)</label>
          <select id="ctxLimit" class="select">
            <option value="4000">4,000 chars (~1k tokens)</option>
            <option value="8000">8,000 chars (~2k tokens)</option>
            <option value="12000" selected>12,000 chars (~3k tokens)</option>
            <option value="24000">24,000 chars (~6k tokens)</option>
            <option value="48000">48,000 chars (~12k tokens)</option>
          </select>
        </div>

        <div class="field-label" style="margin-bottom:8px">Include Sections</div>
        <div class="ctx-sections">
          ${SECTION_DEFS.map((s) => `
            <label class="check-label">
              <input type="checkbox" data-sec="${s.key}" ${sections[s.key] ? "checked" : ""} />
              ${escapeHtml(s.label)}
            </label>
          `).join("")}
        </div>
      </div>

      <div class="card" style="padding:14px">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:10px;flex-wrap:wrap">
          <strong style="font-size:13px">Live Markdown Preview</strong>
          <div id="ctxStats" style="display:flex;gap:6px;align-items:center"></div>
        </div>
        <pre id="ctxPreview" class="ctx-preview">Generating preview…</pre>
      </div>
    </div>
  `;

  const previewEl = root.querySelector("#ctxPreview");
  const statsEl = root.querySelector("#ctxStats");

  const generate = async () => {
    previewEl.textContent = "Generating preview…";
    try {
      const res = await api.post(`/api/projects/${selectedPid}/context`, {
        sections,
        max_chars: maxChars,
      });
      lastResult = res;
      previewEl.textContent = res.markdown || "";
      statsEl.innerHTML = `
        <span class="badge">${res.char_count.toLocaleString()} chars</span>
        <span class="badge badge-accent">~${res.approx_tokens.toLocaleString()} approx tokens</span>
        ${res.truncated ? `<span class="badge badge-warning">Truncated</span>` : ""}
      `;
    } catch (err) {
      previewEl.textContent = `Error: ${err.message}`;
      toast(err.message, "error");
    }
  };

  root.querySelector("#ctxProject").addEventListener("change", (e) => {
    selectedPid = Number(e.target.value);
    generate();
  });
  root.querySelector("#ctxLimit").addEventListener("change", (e) => {
    maxChars = Number(e.target.value);
    generate();
  });
  root.querySelectorAll("[data-sec]").forEach((cb) => {
    cb.addEventListener("change", () => {
      sections[cb.getAttribute("data-sec")] = cb.checked;
      generate();
    });
  });
  root.querySelector("#ctxCopyBtn").addEventListener("click", () => {
    if (lastResult?.markdown) copyText(lastResult.markdown, "AI context copied to clipboard");
  });
  root.querySelector("#ctxExportBtn").addEventListener("click", () => {
    if (!lastResult?.markdown) return;
    const proj = state.projects.find((p) => p.id === selectedPid);
    const filename = `${(proj?.name || "project").toLowerCase().replace(/[^a-z0-9-_]+/g, "-")}-context.md`;
    const blob = new Blob([lastResult.markdown], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    toast(`Exported ${filename}`, "success");
  });

  generate();
}
