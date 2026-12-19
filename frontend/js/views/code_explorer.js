/**
 * Local Code Explorer + AI Context Collection Panel (DevDesk v3.4.0)
 * Strictly read-only, confined to registered project roots, XSS-safe rendering.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { navigate, state } from "../state.js";
import { copyText, escapeHtml, formatBytes, renderSafeMarkdown, toast } from "../ui.js";

function highlightSafe(code) {
  let out = escapeHtml(code || "");
  out = out.replace(/(\/\/[^\n]*|#[^\n]*)/g, '<span style="color:var(--text-muted)">$1</span>');
  out = out.replace(/(&quot;[^&]*&quot;|&#39;[^&]*&#39;)/g, '<span style="color:var(--success)">$1</span>');
  out = out.replace(/\b(def|class|return|import|from|const|let|var|function|async|await|fn|pub|struct|if|else|for|while|try|except|SELECT|FROM|WHERE)\b/g, '<span style="color:var(--accent)">$1</span>');
  return out.split("\n").map((ln) => `<span class="code-line">${ln || " "}</span>`).join("");
}

export async function renderCodeExplorer(root, initialProjectId) {
  if (!state.projects.length) {
    root.innerHTML = `<div class="page-header"><div><h1 class="page-title">Code Explorer</h1></div></div><div class="empty-state"><div class="empty-title">No projects registered</div></div>`;
    return;
  }

  let pid = Number(initialProjectId) || state.projects[0].id;
  if (!state.projects.some((p) => p.id === pid)) pid = state.projects[0].id;
  let mode = "files"; // files | search | diff
  let currentFile = null;
  let wordWrap = true;
  let mdPreview = false;
  let treeFilter = "";
  let contextBasket = []; // [{label, source, content}]
  let contextBudget = 12000;
  let recentFiles = [];
  let diffStaged = false;

  const expandedDirs = new Set();
  const dirCache = new Map();

  const loadDir = async (rel = "") => {
    const res = await api.get(`/api/explorer/tree?project_id=${pid}&path=${encodeURIComponent(rel)}`);
    dirCache.set(rel, res.entries || []);
    return res.entries || [];
  };

  const openFile = async (rel) => {
    try {
      const f = await api.get(`/api/explorer/file?project_id=${pid}&path=${encodeURIComponent(rel)}`);
      currentFile = f;
      mdPreview = false;
      recentFiles = [rel, ...recentFiles.filter((x) => x !== rel)].slice(0, 6);
      draw();
    } catch (err) {
      toast(err.message, "error");
    }
  };

  const renderTreeNodes = (rel, depth = 0) => {
    const entries = dirCache.get(rel) || [];
    const q = treeFilter.trim().toLowerCase();
    return entries
      .filter((e) => !q || e.is_dir || e.name.toLowerCase().includes(q))
      .map((e) => {
        const pad = 8 + depth * 12;
        if (e.is_dir) {
          const isExp = expandedDirs.has(e.rel_path);
          return `
            <button type="button" class="nav-item" style="height:26px;padding-left:${pad}px;font-size:12px" data-dir="${escapeHtml(e.rel_path)}">
              <span style="opacity:0.6;font-size:10px">${isExp ? "▾" : "▸"}</span>
              ${icon("projects", 13)}
              <span class="truncate">${escapeHtml(e.name)}</span>
            </button>
            ${isExp ? renderTreeNodes(e.rel_path, depth + 1) : ""}
          `;
        }
        const active = currentFile?.rel_path === e.rel_path;
        return `
          <button type="button" class="nav-item ${active ? "active" : ""}" style="height:25px;padding-left:${pad + 10}px;font-size:12px" data-file="${escapeHtml(e.rel_path)}">
            ${icon("fileText", 12)}
            <span class="truncate">${escapeHtml(e.name)}</span>
          </button>
        `;
      })
      .join("");
  };

  const basketMarkdown = () => {
    if (!contextBasket.length) return "";
    const parts = contextBasket.map((it) => `### ${it.label}\n_Source: \`${it.source}\`_\n\`\`\`\n${it.content}\n\`\`\``);
    const full = parts.join("\n\n");
    return full.length > contextBudget ? full.slice(0, contextBudget) + "\n...(truncated at budget)" : full;
  };

  const draw = async () => {
    if (!dirCache.has("")) {
      try { await loadDir(""); } catch (err) { toast(err.message, "error"); }
    }

    const totalBasketChars = contextBasket.reduce((s, x) => s + x.content.length, 0);
    const approxTokens = Math.max(0, Math.round(totalBasketChars / 4));

    root.innerHTML = `
      <div class="page-header" style="margin-bottom:10px">
        <div>
          <h1 class="page-title">Code Explorer</h1>
          <p class="page-subtitle">Read-only source viewer, bounded search, Git diff &amp; AI context basket</p>
        </div>
        <div class="page-actions">
          <select id="ceProjSel" class="select" style="min-width:170px">${state.projects.map((p) => `<option value="${p.id}" ${p.id === pid ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}</select>
          <div class="segmented">
            <button class="seg-btn ${mode === "files" ? "active" : ""}" data-cemode="files">Files</button>
            <button class="seg-btn ${mode === "search" ? "active" : ""}" data-cemode="search">Search</button>
            <button class="seg-btn ${mode === "diff" ? "active" : ""}" data-cemode="diff">Git Diff</button>
          </div>
        </div>
      </div>

      <div style="display:grid;grid-template-columns:240px minmax(0,1fr) 260px;gap:12px;align-items:start" id="ceGrid">
        <!-- Left File Tree -->
        <div class="card" style="padding:8px;max-height:70vh;overflow-y:auto">
          <input id="ceTreeFilter" class="input" style="height:28px;font-size:12px;margin-bottom:6px" placeholder="Filter files…" value="${escapeHtml(treeFilter)}" />
          <div id="ceTreeBody">${renderTreeNodes("") || `<div class="muted" style="font-size:12px;padding:8px">No readable files.</div>`}</div>
        </div>

        <!-- Center Viewer / Search / Diff -->
        <div class="card" style="padding:12px;min-height:460px;overflow:hidden">
          ${mode === "files" ? `
            ${currentFile ? `
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px;flex-wrap:wrap">
                <div style="min-width:0">
                  <strong class="mono" style="font-size:12px">${escapeHtml(currentFile.rel_path)}</strong>
                  <div class="muted" style="font-size:11px">${escapeHtml(currentFile.language)} · ${formatBytes(currentFile.size_bytes)} · ${currentFile.line_count} lines</div>
                </div>
                <div style="display:flex;gap:4px;flex-wrap:wrap">
                  ${currentFile.language === "markdown" ? `<button class="btn btn-sm" type="button" id="ceMdToggle">${mdPreview ? "Raw" : "Preview"}</button>` : ""}
                  <button class="btn btn-sm" type="button" id="ceWrapToggle">${wordWrap ? "No wrap" : "Wrap"}</button>
                  <button class="btn btn-sm" type="button" id="ceCopyRel">${icon("copy", 12)}Path</button>
                  <button class="btn btn-sm" type="button" id="ceCopyFile">${icon("copy", 12)}Code</button>
                  <button class="btn btn-sm btn-primary" type="button" id="ceAddBasket" ${currentFile.is_binary ? "disabled" : ""}>+ Context</button>
                </div>
              </div>
              ${currentFile.is_binary
                ? `<div class="notice warning">${icon("alert", 15)}<span>${escapeHtml(currentFile.error || "Binary file cannot be displayed.")}</span></div>`
                : mdPreview
                  ? `<div class="code-block" style="max-height:60vh;overflow:auto;font-family:var(--font-sans)">${renderSafeMarkdown(currentFile.content)}</div>`
                  : `<pre class="code-block code-lined" style="max-height:60vh;overflow:auto;white-space:${wordWrap ? "pre-wrap" : "pre"}">${highlightSafe(currentFile.content)}</pre>`}
            ` : `<div class="empty-state" style="border:none;padding:48px 16px"><div class="empty-icon">${icon("fileText", 20)}</div><div class="empty-title">Select a file to inspect</div><div class="empty-desc">Sensitive files (<code>.env*</code>, keys, credentials, <code>.git</code>, <code>node_modules</code>, <code>.venv</code>) are excluded automatically.</div></div>`}
          ` : ""}

          ${mode === "search" ? `
            <form id="ceSearchForm" style="display:flex;gap:6px;margin-bottom:10px;flex-wrap:wrap">
              <input id="ceSearchQ" class="input" style="flex:1;min-width:160px;height:30px" placeholder="Literal text search (min 2 chars)…" />
              <input id="ceSearchExt" class="input mono" style="width:90px;height:30px" placeholder=".py,.js" />
              <label class="check-label" style="font-size:12px"><input id="ceCase" type="checkbox" />Case</label>
              <button class="btn btn-primary btn-sm" type="submit">Search</button>
            </form>
            <div id="ceSearchOut" class="muted" style="font-size:12px">Enter a literal query to search supported source files inside this project.</div>
          ` : ""}

          ${mode === "diff" ? `
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
              <div class="segmented">
                <button class="seg-btn ${!diffStaged ? "active" : ""}" data-diff="0">Unstaged</button>
                <button class="seg-btn ${diffStaged ? "active" : ""}" data-diff="1">Staged</button>
              </div>
              <button class="btn btn-sm" type="button" id="ceAddDiffBasket">+ Add Diff to Context</button>
            </div>
            <div id="ceDiffOut" class="muted" style="font-size:12px">Loading diff…</div>
          ` : ""}
        </div>

        <!-- Right AI Context Collection Panel -->
        <div class="card" style="padding:10px;display:flex;flex-direction:column;gap:8px;max-height:70vh;overflow-y:auto">
          <div style="display:flex;justify-content:space-between;align-items:center">
            <strong style="font-size:12.5px">AI Context Basket</strong>
            <span class="badge badge-accent">~${approxTokens} tok</span>
          </div>
          <div class="muted" style="font-size:11px">${totalBasketChars.toLocaleString()} / ${contextBudget.toLocaleString()} chars${totalBasketChars > contextBudget ? ` · <span style="color:var(--warning)">Truncated</span>` : ""}</div>
          <div class="progress-track"><div class="progress-fill ${totalBasketChars > contextBudget ? "warning" : ""}" style="width:${Math.min(100, Math.round((totalBasketChars / contextBudget) * 100))}%"></div></div>
          ${contextBasket.length ? `
            <div class="list-stack">
              ${contextBasket.map((it, idx) => `
                <div class="list-row" style="padding:6px 8px">
                  <div class="list-row-main"><div class="list-row-title truncate" style="font-size:11.5px">${escapeHtml(it.label)}</div><div class="muted" style="font-size:10px">${it.content.length.toLocaleString()} chars</div></div>
                  <button class="fav-btn" style="width:20px;height:20px" type="button" data-bdel="${idx}">${icon("x", 11)}</button>
                </div>
              `).join("")}
            </div>
            <div style="display:flex;flex-direction:column;gap:6px;margin-top:4px">
              <button class="btn btn-sm" type="button" id="ceCopyBasket">${icon("copy", 12)}Copy Context</button>
              <button class="btn btn-sm btn-primary" type="button" id="ceSendWf">${icon("sparkles", 12)}Save as AI Workflow</button>
            </div>
          ` : `<div class="muted" style="font-size:11.5px">Add files or diffs explicitly to assemble deterministic AI context.</div>`}
        </div>
      </div>
    `;

    root.querySelector("#ceProjSel").addEventListener("change", (e) => {
      pid = Number(e.target.value);
      dirCache.clear(); expandedDirs.clear(); currentFile = null; recentFiles = [];
      draw();
    });
    root.querySelectorAll("[data-cemode]").forEach((b) => b.addEventListener("click", () => { mode = b.getAttribute("data-cemode"); draw(); }));
    root.querySelector("#ceTreeFilter").addEventListener("input", (e) => {
      treeFilter = e.target.value;
      root.querySelector("#ceTreeBody").innerHTML = renderTreeNodes("");
      bindTree();
    });

    const bindTree = () => {
      root.querySelectorAll("[data-dir]").forEach((b) => b.addEventListener("click", async () => {
        const d = b.getAttribute("data-dir");
        if (expandedDirs.has(d)) expandedDirs.delete(d);
        else { expandedDirs.add(d); if (!dirCache.has(d)) await loadDir(d); }
        root.querySelector("#ceTreeBody").innerHTML = renderTreeNodes("");
        bindTree();
      }));
      root.querySelectorAll("[data-file]").forEach((b) => b.addEventListener("click", () => { mode = "files"; openFile(b.getAttribute("data-file")); }));
    };
    bindTree();

    root.querySelector("#ceMdToggle")?.addEventListener("click", () => { mdPreview = !mdPreview; draw(); });
    root.querySelector("#ceWrapToggle")?.addEventListener("click", () => { wordWrap = !wordWrap; draw(); });
    root.querySelector("#ceCopyRel")?.addEventListener("click", () => copyText(currentFile.rel_path, "Relative path copied"));
    root.querySelector("#ceCopyFile")?.addEventListener("click", () => copyText(currentFile.content, "File content copied"));
    root.querySelector("#ceAddBasket")?.addEventListener("click", () => {
      if (!currentFile || currentFile.is_binary) return;
      contextBasket.push({ label: currentFile.name, source: currentFile.rel_path, content: currentFile.content });
      toast(`Added ${currentFile.name} to context basket`, "success");
      draw();
    });
    root.querySelectorAll("[data-bdel]").forEach((b) => b.addEventListener("click", () => { contextBasket.splice(Number(b.getAttribute("data-bdel")), 1); draw(); }));
    root.querySelector("#ceCopyBasket")?.addEventListener("click", () => copyText(basketMarkdown(), "Context basket copied"));
    root.querySelector("#ceSendWf")?.addEventListener("click", async () => {
      const md = basketMarkdown();
      await api.post("/api/ai-workflows", {
        project_id: pid,
        agent_id: "antigravity",
        task_type: "review",
        objective: `Context review (${contextBasket.length} item${contextBasket.length === 1 ? "" : "s"})`,
        prompt_markdown: md,
        create_handoff: true,
        create_agent_task: true,
      });
      toast("Saved as linked AI Workflow!", "success");
      navigate("/ai-workflows");
    });

    if (mode === "search") {
      root.querySelector("#ceSearchForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        const q = root.querySelector("#ceSearchQ").value.trim();
        const extRaw = root.querySelector("#ceSearchExt").value.trim();
        const out = root.querySelector("#ceSearchOut");
        out.textContent = "Searching…";
        try {
          const res = await api.post("/api/explorer/search", {
            project_id: pid, query: q,
            case_sensitive: root.querySelector("#ceCase").checked,
            extensions: extRaw ? extRaw.split(",") : [],
          });
          out.innerHTML = `
            <div class="muted" style="margin-bottom:6px">${res.matches.length} match(es) across ${res.files_scanned} file(s) in ${res.elapsed_ms}ms${res.truncated ? " (truncated)" : ""}</div>
            <div class="list-stack">
              ${res.matches.map((m) => `<div class="list-row" style="padding:6px 8px;cursor:pointer" data-sm="${escapeHtml(m.rel_path)}"><div class="list-row-main"><div class="mono" style="font-size:11px"><strong>${escapeHtml(m.rel_path)}</strong>:${m.line}</div><div class="muted truncate mono" style="font-size:11px">${escapeHtml(m.snippet)}</div></div></div>`).join("") || "<div>No matches found.</div>"}
            </div>
          `;
          out.querySelectorAll("[data-sm]").forEach((row) => row.addEventListener("click", () => { mode = "files"; openFile(row.getAttribute("data-sm")); }));
        } catch (err) { out.textContent = err.message; }
      });
    }

    if (mode === "diff") {
      root.querySelectorAll("[data-diff]").forEach((b) => b.addEventListener("click", () => { diffStaged = b.getAttribute("data-diff") === "1"; draw(); }));
      const diffEl = root.querySelector("#ceDiffOut");
      try {
        const d = await api.get(`/api/explorer/diff?project_id=${pid}&staged=${diffStaged ? "1" : "0"}`);
        if (d.diff) {
          diffEl.innerHTML = `<div class="muted" style="margin-bottom:6px">+${d.added} / -${d.removed} lines${d.truncated ? " (truncated)" : ""}</div><pre class="code-block" style="max-height:56vh;overflow:auto">${escapeHtml(d.diff)}</pre>`;
          root.querySelector("#ceAddDiffBasket")?.addEventListener("click", () => {
            contextBasket.push({ label: diffStaged ? "Staged Git Diff" : "Unstaged Git Diff", source: "git diff", content: d.diff.slice(0, 8000) });
            toast("Diff added to context basket", "success");
            draw();
          });
        } else {
          diffEl.textContent = d.error || "No changes in this diff view.";
        }
      } catch (err) { diffEl.textContent = err.message; }
    }
  };

  draw();
}
