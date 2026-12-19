/**
 * Universal Workspace Search Command Palette (Ctrl+K) — DevDesk v2.0.
 */

import { api } from "./api.js";
import { icon } from "./icons.js";
import { navigate, state } from "./state.js";
import { copyText, escapeHtml, highlightMatch } from "./ui.js";

let isOpen = false;
let selectedIdx = 0;
let filteredItems = [];
let keyHandler = null;
let searchDebounce = null;

function staticItems(hooks) {
  return [
    { group: "Navigate", title: "Overview", sub: "Developer operating center", icon: "overview", action: () => navigate("/overview") },
    { group: "Navigate", title: "Projects", sub: "Project intelligence & repositories", icon: "projects", action: () => navigate("/projects") },
    { group: "Navigate", title: "Git Intelligence", sub: "Heatmap, branches & timeline", icon: "git", action: () => navigate("/git-activity") },
    { group: "Navigate", title: "AI Handoff Center", sub: "Deterministic prompt builder", icon: "sparkles", action: () => navigate("/ai-handoff") },
    { group: "Navigate", title: "Focus Mode", sub: "Work sessions & timers", icon: "clock", action: () => navigate("/focus") },
    { group: "Navigate", title: "Command Vault", sub: "Copy-only snippet library", icon: "terminal", action: () => navigate("/command-vault") },
    { group: "Navigate", title: "Notes and Tasks", sub: "Checklists & notes", icon: "tasks", action: () => navigate("/notes-tasks") },
    { group: "Navigate", title: "Storage Intelligence", sub: "Artifact directory analyzer", icon: "hardDrive", action: () => navigate("/storage") },
    { group: "Navigate", title: "System Monitor", sub: "CPU, RAM, disk, battery, GPU", icon: "cpu", action: () => navigate("/system") },
    { group: "Navigate", title: "Portfolio Studio", sub: "Checklists & templates", icon: "briefcase", action: () => navigate("/portfolio") },
    { group: "Navigate", title: "Analytics", sub: "Local reports & trends", icon: "barChart", action: () => navigate("/analytics") },
    { group: "Navigate", title: "Settings & Backups", sub: "Themes, widgets, SQLite backups", icon: "settings", action: () => navigate("/settings") },
    { group: "Actions", title: "Discover Local Projects", sub: `Scan ${state.settings.discovery_dir}`, icon: "search", action: () => hooks.discoverProjects?.() },
    { group: "Actions", title: "Refresh Git Status", sub: "Re-read local repositories", icon: "refresh", action: () => hooks.refreshAll?.() },
    { group: "Actions", title: "Cycle Theme", sub: "Dark / OLED / Light / System", icon: "moon", action: () => hooks.cycleTheme?.() },
  ];
}

export function closePalette() {
  isOpen = false;
  if (searchDebounce) { window.clearTimeout(searchDebounce); searchDebounce = null; }
  const root = document.getElementById("paletteRoot");
  if (root) root.innerHTML = "";
  if (keyHandler) {
    document.removeEventListener("keydown", keyHandler);
    keyHandler = null;
  }
}

export function openPalette(hooks = {}) {
  if (isOpen) { closePalette(); return; }
  isOpen = true;
  selectedIdx = 0;

  const base = staticItems(hooks);
  const root = document.getElementById("paletteRoot");
  if (!root) return;

  root.innerHTML = `
    <div class="palette-backdrop" role="dialog" aria-modal="true" aria-label="Universal workspace search">
      <div class="palette-panel">
        <div class="palette-input-row">
          ${icon("search", 16)}
          <input id="paletteInput" class="palette-input" type="text" placeholder="Search projects, notes, tasks, commands, milestones, handoffs…" autocomplete="off" />
          <span class="kbd">Esc</span>
        </div>
        <div id="paletteList" class="palette-list"></div>
        <div class="palette-footer"><span>↑↓ Navigate</span><span>↵ Select</span><span>Esc Close</span></div>
      </div>
    </div>
  `;

  const backdrop = root.querySelector(".palette-backdrop");
  const input = root.querySelector("#paletteInput");
  const listEl = root.querySelector("#paletteList");

  const renderList = (items, query) => {
    filteredItems = items;
    if (selectedIdx >= filteredItems.length) selectedIdx = Math.max(0, filteredItems.length - 1);
    if (!filteredItems.length) {
      listEl.innerHTML = `<div class="empty-state" style="border:none;padding:28px 16px"><div class="empty-title">No matching results</div></div>`;
      return;
    }
    let lastGroup = "";
    const parts = [];
    filteredItems.forEach((item, idx) => {
      if (item.group !== lastGroup) {
        lastGroup = item.group;
        parts.push(`<div class="palette-group-label">${escapeHtml(lastGroup)}</div>`);
      }
      parts.push(`
        <button type="button" class="palette-item ${idx === selectedIdx ? "active" : ""}" data-pidx="${idx}">
          ${icon(item.icon || "arrowRight", 15)}
          <div class="palette-item-main">
            <div class="palette-item-title">${highlightMatch(item.title, query)}</div>
            <div class="palette-item-sub">${highlightMatch(item.sub || "", query)}</div>
          </div>
          <span class="badge">${escapeHtml(item.group)}</span>
        </button>
      `);
    });
    listEl.innerHTML = parts.join("");
    listEl.querySelectorAll("[data-pidx]").forEach((btn) => {
      btn.addEventListener("mouseenter", () => {
        selectedIdx = Number(btn.getAttribute("data-pidx"));
        listEl.querySelectorAll("[data-pidx]").forEach((b, i) => b.classList.toggle("active", i === selectedIdx));
      });
      btn.addEventListener("click", () => {
        const chosen = filteredItems[Number(btn.getAttribute("data-pidx"))];
        closePalette();
        chosen?.action?.();
      });
    });
  };

  const runSearch = async (q) => {
    const trimmed = q.trim();
    const localMatches = trimmed
      ? base.filter((i) => i.title.toLowerCase().includes(trimmed.toLowerCase()) || i.sub.toLowerCase().includes(trimmed.toLowerCase()))
      : base;

    if (!trimmed) { renderList(localMatches, ""); return; }
    try {
      const res = await api.get(`/api/search?q=${encodeURIComponent(trimmed)}`);
      const iconMap = {
        project: "projects", note: "fileText", task: "tasks", command: "copy",
        milestone: "flag", handoff: "sparkles", agent: "cpu", agent_task: "tasks",
        quota: "barChart", knowledge: "fileText", snippet: "terminal",
        journal: "flag", workspace: "play", workflow: "sparkles", plan: "flag", portfolio: "briefcase",
      };
      const remote = (res.results || []).map((r) => ({
        group: r.kind.charAt(0).toUpperCase() + r.kind.slice(1) + "s",
        title: r.title,
        sub: r.sub || "",
        icon: iconMap[r.kind] || "info",
        action: () => (r.copy ? copyText(r.copy, `Copied: ${r.title}`) : navigate(r.href)),
      }));
      renderList([...localMatches, ...remote], trimmed);
    } catch {
      renderList(localMatches, trimmed);
    }
  };

  backdrop.addEventListener("click", (e) => { if (e.target === backdrop) closePalette(); });
  input.addEventListener("input", () => {
    selectedIdx = 0;
    if (searchDebounce) window.clearTimeout(searchDebounce);
    searchDebounce = window.setTimeout(() => runSearch(input.value), 120);
  });

  keyHandler = (e) => {
    if (e.key === "Escape") { e.preventDefault(); closePalette(); }
    else if (e.key === "ArrowDown" && filteredItems.length) { e.preventDefault(); selectedIdx = (selectedIdx + 1) % filteredItems.length; renderList(filteredItems, input.value); }
    else if (e.key === "ArrowUp" && filteredItems.length) { e.preventDefault(); selectedIdx = (selectedIdx - 1 + filteredItems.length) % filteredItems.length; renderList(filteredItems, input.value); }
    else if (e.key === "Enter" && filteredItems.length) { e.preventDefault(); const c = filteredItems[selectedIdx]; closePalette(); c?.action?.(); }
  };
  document.addEventListener("keydown", keyHandler);
  renderList(base, "");
  input.focus();
}
