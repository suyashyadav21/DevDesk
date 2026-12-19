/**
 * DevDesk v2.0 Application Bootstrap, Shell Chrome, Routing & Shortcuts.
 */

import { api } from "./api.js";
import { icon } from "./icons.js";
import { openPalette } from "./palette.js";
import { applyAppearance, navigate, parseHash, state } from "./state.js";
import { closeModal, escapeHtml, formatDuration, openContextMenu, openModal, setWorkspaceStatus, toast } from "./ui.js";
import { renderActivity } from "./views/activity.js";
import { renderAiAgents } from "./views/ai_agents.js";
import { renderAiHandoff } from "./views/ai_handoff.js";
import { renderAiPlanner } from "./views/ai_planner.js";
import { renderAiQuotas } from "./views/ai_quotas.js";
import { renderAiWorkflows } from "./views/ai_workflows.js";
import { renderAnalytics } from "./views/analytics.js";
import { renderCodeExplorer } from "./views/code_explorer.js";
import { renderCommandVault } from "./views/command_vault.js";
import { renderDependencies } from "./views/dependencies.js";
import { renderDiagnostics } from "./views/diagnostics.js";
import { renderEnvironment } from "./views/environment.js";
import { renderFocus } from "./views/focus.js";
import { renderGitActivity } from "./views/git_activity.js";
import { renderIntelligence } from "./views/intelligence.js";
import { renderJournal } from "./views/journal.js";
import { renderKnowledge } from "./views/knowledge.js";
import { renderLauncher } from "./views/launcher.js";
import { renderNotesTasks } from "./views/notes_tasks.js";
import { renderOverview } from "./views/overview.js";
import { renderPortfolio } from "./views/portfolio.js";
import { renderProjectDetail } from "./views/project_detail.js";
import { renderProjects } from "./views/projects.js";
import { renderSettings } from "./views/settings.js";
import { renderSnippets } from "./views/snippets.js";
import { renderStorage } from "./views/storage.js";
import { renderSystem } from "./views/system.js";

const NAV_GROUPS = [
  {
    label: "Workspace",
    items: [
      { id: "overview", label: "Command Center", href: "#/overview", icon: "overview" },
      { id: "projects", label: "Projects", href: "#/projects", icon: "projects" },
      { id: "git-activity", label: "Git Intelligence", href: "#/git-activity", icon: "git" },
      { id: "notes-tasks", label: "Tasks & Kanban", href: "#/notes-tasks", icon: "tasks" },
      { id: "launcher", label: "Launcher", href: "#/launcher", icon: "play" },
    ],
  },
  {
    label: "AI Workflows",
    items: [
      { id: "ai-workflows", label: "Workflow Center", href: "#/ai-workflows", icon: "sparkles" },
      { id: "ai-handoff", label: "Handoff Builder", href: "#/ai-handoff", icon: "fileText" },
      { id: "ai-planner", label: "Session Planner", href: "#/ai-planner", icon: "flag" },
      { id: "ai-agents", label: "AI Agents", href: "#/ai-agents", icon: "cpu" },
      { id: "ai-quotas", label: "AI Quotas", href: "#/ai-quotas", icon: "barChart" },
    ],
  },
  {
    label: "Knowledge",
    items: [
      { id: "knowledge", label: "Knowledge Base", href: "#/knowledge", icon: "fileText" },
      { id: "snippets", label: "Snippet Vault", href: "#/snippets", icon: "terminal" },
      { id: "command-vault", label: "Command Vault", href: "#/command-vault", icon: "copy" },
      { id: "journal", label: "Dev Journal", href: "#/journal", icon: "flag" },
    ],
  },
  {
    label: "Intelligence",
    items: [
      { id: "intelligence", label: "Project Intel", href: "#/intelligence", icon: "search" },
      { id: "explorer", label: "Code Explorer", href: "#/explorer", icon: "fileText" },
      { id: "activity", label: "Activity Timeline", href: "#/activity", icon: "clock" },
      { id: "focus", label: "Focus Mode", href: "#/focus", icon: "play" },
      { id: "dependencies", label: "Dependencies", href: "#/dependencies", icon: "database" },
      { id: "environment", label: "Environment", href: "#/environment", icon: "settings" },
      { id: "portfolio", label: "Portfolio Studio", href: "#/portfolio", icon: "briefcase" },
      { id: "analytics", label: "Analytics", href: "#/analytics", icon: "barChart" },
    ],
  },
  {
    label: "System",
    items: [
      { id: "storage", label: "Storage", href: "#/storage", icon: "hardDrive" },
      { id: "system", label: "System Monitor", href: "#/system", icon: "cpu" },
      { id: "diagnostics", label: "Diagnostics", href: "#/diagnostics", icon: "check" },
      { id: "settings", label: "Settings", href: "#/settings", icon: "settings" },
    ],
  },
];

let refreshTimer = null;
let focusPillTimer = null;

const collapsedGroups = new Set(JSON.parse(localStorage.getItem("devdesk_collapsed_nav") || "[]"));

function renderSidebar() {
  const nav = document.getElementById("sidebarNav");
  if (!nav) return;
  const activeId = state.route.view === "project" ? "projects" : state.route.view;
  const attentionCount = state.projects.filter((p) => p.git?.needs_attention).length;
  const pendingTasks = state.tasks.filter((t) => t.status === "pending").length;

  nav.innerHTML = NAV_GROUPS.map((g) => {
    const isCollapsed = collapsedGroups.has(g.label);
    return `
      <button type="button" class="nav-section-label ${isCollapsed ? "collapsed" : ""}" data-navgroup="${escapeHtml(g.label)}" aria-expanded="${!isCollapsed}" title="${escapeHtml(g.label)}">
        <span>${escapeHtml(g.label)}</span>
        <span class="nav-group-chevron" aria-hidden="true">▾</span>
      </button>
      <div class="nav-group-items ${isCollapsed ? "collapsed" : ""}">
        ${g.items.map((item) => {
          let badge = "";
          if (item.id === "projects" && state.projects.length) badge = `<span class="nav-badge">${state.projects.length}</span>`;
          else if (item.id === "git-activity" && attentionCount > 0) badge = `<span class="nav-badge warn">${attentionCount}</span>`;
          else if (item.id === "notes-tasks" && pendingTasks > 0) badge = `<span class="nav-badge">${pendingTasks}</span>`;
          return `
            <a href="${item.href}" class="nav-item ${activeId === item.id ? "active" : ""}" title="${escapeHtml(item.label)}" aria-label="${escapeHtml(item.label)}" ${activeId === item.id ? 'aria-current="page"' : ""}>
              ${icon(item.icon, 16)}
              <span class="nav-label">${escapeHtml(item.label)}</span>
              ${badge}
            </a>
          `;
        }).join("")}
      </div>
    `;
  }).join("");

  nav.querySelectorAll("[data-navgroup]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const lbl = btn.getAttribute("data-navgroup");
      if (collapsedGroups.has(lbl)) collapsedGroups.delete(lbl);
      else collapsedGroups.add(lbl);
      localStorage.setItem("devdesk_collapsed_nav", JSON.stringify(Array.from(collapsedGroups)));
      renderSidebar();
    });
  });
}

function openShortcutsModal() {
  openModal({
    title: "Keyboard Shortcuts",
    bodyHtml: `
      <div class="shortcuts-grid">
        <span>Open universal search / command palette</span><span class="kbd">Ctrl+K</span>
        <span>Open keyboard shortcuts guide</span><span class="kbd">Ctrl+/ or ?</span>
        <span>Close active modal or palette</span><span class="kbd">Esc</span>
        <span>Navigate palette items</span><span class="kbd">↑ / ↓</span>
        <span>Select highlighted item</span><span class="kbd">Enter</span>
        <span>Quickly jump to Overview</span><span class="kbd">Alt+1</span>
        <span>Quickly jump to Projects</span><span class="kbd">Alt+2</span>
        <span>Quickly jump to AI Handoff</span><span class="kbd">Alt+3</span>
        <span>Quickly jump to Focus Mode</span><span class="kbd">Alt+4</span>
      </div>
    `,
    footerHtml: `<button class="btn btn-primary" type="button" data-modal-close>Done</button>`,
  });
}

function setBreadcrumbs(items) {
  const el = document.getElementById("breadcrumbs");
  if (!el) return;
  el.innerHTML = items.map((c, idx) => {
    const sep = idx > 0 ? `<span class="crumb-sep">/</span>` : "";
    return c.href && idx < items.length - 1
      ? `${sep}<a href="${escapeHtml(c.href)}" class="crumb-link">${escapeHtml(c.label)}</a>`
      : `${sep}<span class="crumb-current">${escapeHtml(c.label)}</span>`;
  }).join("");
}

function updateTopbarIcons() {
  document.getElementById("sidebarToggleBtn").innerHTML = icon("panelLeft", 15);
  document.getElementById("cmdTriggerIcon").innerHTML = icon("search", 14);
  document.getElementById("quickCreateBtn").innerHTML = icon("plus", 15);
  const unread = (state.notifications || []).filter((n) => !n.is_read).length;
  document.getElementById("notifBtn").innerHTML = `${icon("bell", 15)}${unread > 0 ? `<span class="notif-dot"></span>` : ""}`;
  document.getElementById("refreshAllBtn").innerHTML = icon("refresh", 15);
  document.getElementById("themeCycleBtn").innerHTML = icon(document.documentElement.getAttribute("data-theme") === "light" ? "sun" : "moon", 15);
}

function updateActiveFocusPill() {
  const pill = document.getElementById("activeFocusPill");
  if (!pill) return;
  if (focusPillTimer) { window.clearInterval(focusPillTimer); focusPillTimer = null; }
  const s = state.activeSession;
  if (!s) { pill.style.display = "none"; return; }
  pill.style.display = "inline-flex";
  const render = () => {
    let sec = Number(s.accumulated_sec || 0);
    if (s.status === "running" && s.last_resumed_at) {
      sec += Math.max(0, Math.floor((Date.now() - Date.parse(s.last_resumed_at)) / 1000));
    }
    pill.textContent = `● ${formatDuration(sec)}`;
  };
  render();
  if (s.status === "running") focusPillTimer = window.setInterval(render, 1000);
}

function openAddProjectModal() {
  openModal({
    title: "Add Project Manually",
    bodyHtml: `
      <div class="field"><label class="field-label" for="addProjPath">Directory Path</label><input id="addProjPath" class="input mono" placeholder="C:\\Projects\\my-app" required /></div>
      <div class="field"><label class="field-label" for="addProjName">Display Name (optional)</label><input id="addProjName" class="input" placeholder="Defaults to folder name" /></div>
      <div class="field"><label class="field-label" for="addProjDesc">Description (optional)</label><input id="addProjDesc" class="input" /></div>
    `,
    footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="addProjSubmit">Add Project</button>`,
    onMount: (modal) => {
      modal.querySelector("#addProjSubmit").addEventListener("click", async () => {
        const path = modal.querySelector("#addProjPath").value.trim();
        if (!path) { toast("Directory path required.", "warning"); return; }
        try {
          const res = await api.post("/api/projects", { path, name: modal.querySelector("#addProjName").value.trim(), description: modal.querySelector("#addProjDesc").value.trim() });
          const idx = state.projects.findIndex((p) => p.id === res.project.id);
          if (idx >= 0) state.projects[idx] = res.project; else state.projects.push(res.project);
          closeModal();
          renderSidebar();
          toast(res.created ? `Added ${res.project.name}` : `Updated ${res.project.name}`, "success");
          await renderCurrentRoute();
        } catch (err) { toast(err.message, "error"); }
      });
    },
  });
}

async function discoverProjects() {
  setWorkspaceStatus("syncing", "Scanning…");
  try {
    const res = await api.post("/api/projects/discover", {});
    state.projects = res.projects || [];
    setWorkspaceStatus("ready", `Local · ${state.projects.length} repos`);
    renderSidebar();
    toast(`Discovery: ${res.added} added, ${res.updated} refreshed`, "success");
    await renderCurrentRoute();
  } catch (err) {
    setWorkspaceStatus("offline", "Scan failed");
    toast(err.message, "error");
  }
}

async function refreshAll(silent = false) {
  if (state.syncing) return;
  state.syncing = true;
  if (!silent) setWorkspaceStatus("syncing", "Refreshing…");
  try {
    const res = await api.post("/api/cache/refresh", {});
    state.projects = res.projects || state.projects;
    setWorkspaceStatus("ready", `Local · ${state.projects.length} repos`);
    renderSidebar();
    if (!silent) { toast("Git status refreshed", "success"); await renderCurrentRoute(); }
  } catch (err) {
    setWorkspaceStatus("offline", "Offline");
    if (!silent) toast(err.message, "error");
  } finally {
    state.syncing = false;
  }
}

async function cycleTheme() {
  const order = ["dark", "oled", "light", "system"];
  const nextTheme = order[(order.indexOf(state.settings.theme) + 1) % order.length];
  try {
    const res = await api.patch("/api/settings", { theme: nextTheme });
    state.settings = res.settings;
    applyAppearance(state.settings);
    updateTopbarIcons();
    toast(`Theme: ${nextTheme}`, "info");
    if (state.route.view === "settings") await renderCurrentRoute();
  } catch (err) { toast(err.message, "error"); }
}

function restartRefreshTimer() {
  if (refreshTimer) window.clearInterval(refreshTimer);
  const sec = Math.max(15, Number(state.settings.refresh_interval_sec || 60));
  refreshTimer = window.setInterval(() => refreshAll(true), sec * 1000);
}

async function reloadBootstrap() {
  const data = await api.get("/api/bootstrap");
  state.app = data.app || state.app;
  const verPill = document.getElementById("sidebarVersionPill");
  if (verPill && state.app?.version) verPill.textContent = state.app.version;
  state.settings = data.settings || state.settings;
  state.projects = data.projects || [];
  state.tasks = data.tasks || [];
  state.commands = data.commands || [];
  state.milestones = data.milestones || [];
  state.notes = data.notes || [];
  state.notifications = data.notifications || [];
  state.activeSession = data.active_session || null;
  applyAppearance(state.settings);
  updateTopbarIcons();
  updateActiveFocusPill();
  setWorkspaceStatus("ready", `Local · ${state.projects.length} repos`);
  await renderCurrentRoute();
}

const hooks = {
  setBreadcrumbs,
  updateSidebarBadges: renderSidebar,
  updateActiveFocusPill,
  discoverProjects,
  refreshAll: () => refreshAll(false),
  openAddProjectModal,
  cycleTheme,
  restartRefreshTimer,
  reloadBootstrap,
};

async function renderCurrentRoute() {
  state.route = parseHash();
  try { localStorage.setItem("devdesk_last_route", window.location.hash || "#/overview"); } catch { /* ignore */ }
  renderSidebar();
  const root = document.getElementById("viewRoot");
  if (!root) return;
  root.style.animation = "none";
  void root.offsetWidth;
  root.style.animation = "";

  const labelMap = {
    overview: "Command Center",
    projects: "Projects",
    "git-activity": "Git Intelligence",
    "command-vault": "Command Vault",
    snippets: "Snippet Vault",
    knowledge: "Knowledge Base",
    journal: "Development Journal",
    "notes-tasks": "Tasks & Kanban",
    "ai-handoff": "AI Handoff Builder",
    "ai-workflows": "AI Workflow Center",
    "ai-planner": "AI Session Planner",
    "ai-agents": "AI Agents",
    "ai-quotas": "AI Quotas",
    launcher: "Workspace Launcher",
    environment: "Environment Inspector",
    dependencies: "Dependency Intelligence",
    intelligence: "Project Intelligence Center",
    explorer: "Local Code Explorer",
    activity: "Activity Timeline",
    focus: "Focus Mode",
    storage: "Storage Intelligence",
    system: "System Monitor",
    diagnostics: "Diagnostics & Maintenance",
    portfolio: "Portfolio Studio",
    analytics: "Analytics",
    settings: "Settings",
  };
  if (state.route.view !== "project") {
    setBreadcrumbs([{ label: "DevDesk", href: "#/overview" }, { label: labelMap[state.route.view] || "Command Center" }]);
  }

  switch (state.route.view) {
    case "overview": await renderOverview(root, hooks); break;
    case "projects": await renderProjects(root, hooks); break;
    case "project": await renderProjectDetail(root, state.route.param, hooks); break;
    case "git-activity": await renderGitActivity(root, hooks); break;
    case "command-vault": await renderCommandVault(root, hooks); break;
    case "snippets": await renderSnippets(root); break;
    case "knowledge": await renderKnowledge(root); break;
    case "journal": await renderJournal(root); break;
    case "notes-tasks": await renderNotesTasks(root, hooks); break;
    case "ai-handoff": await renderAiHandoff(root, state.route.param); break;
    case "ai-workflows": await renderAiWorkflows(root); break;
    case "ai-planner": await renderAiPlanner(root); break;
    case "ai-agents": await renderAiAgents(root); break;
    case "ai-quotas": await renderAiQuotas(root); break;
    case "launcher": await renderLauncher(root); break;
    case "environment": await renderEnvironment(root); break;
    case "dependencies": await renderDependencies(root); break;
    case "intelligence": await renderIntelligence(root, state.route.param); break;
    case "explorer": await renderCodeExplorer(root, state.route.param); break;
    case "activity": await renderActivity(root); break;
    case "focus": await renderFocus(root, hooks); break;
    case "storage": await renderStorage(root); break;
    case "system": await renderSystem(root); break;
    case "diagnostics": await renderDiagnostics(root); break;
    case "portfolio": await renderPortfolio(root, state.route.param); break;
    case "analytics": await renderAnalytics(root); break;
    case "settings": await renderSettings(root, hooks); break;
    default: await renderOverview(root, hooks);
  }
}

async function bootstrap() {
  updateTopbarIcons();
  setWorkspaceStatus("syncing", "Loading…");
  try {
    await reloadBootstrap();
    if (!window.location.hash && state.settings.startup_mode !== "overview") {
      const saved = localStorage.getItem("devdesk_last_route");
      if (saved && saved.startsWith("#/")) {
        window.location.hash = saved;
      }
    }
  } catch (err) {
    setWorkspaceStatus("offline", "Backend error");
    toast(`Failed to initialize DevDesk: ${err.message}`, "error");
  }

  document.getElementById("sidebarToggleBtn").addEventListener("click", async () => {
    state.settings.sidebar_collapsed = !state.settings.sidebar_collapsed;
    applyAppearance(state.settings);
    try { await api.patch("/api/settings", { sidebar_collapsed: state.settings.sidebar_collapsed }); } catch { /* ignore */ }
  });
  document.getElementById("activeFocusPill").addEventListener("click", () => navigate("/focus"));
  document.getElementById("cmdPaletteBtn").addEventListener("click", () => openPalette(hooks));
  document.getElementById("quickCreateBtn").addEventListener("click", (e) => {
    openContextMenu(e.currentTarget, [
      { label: "Add Project", icon: "projects", onSelect: openAddProjectModal },
      { label: "Discover Repositories", icon: "search", onSelect: discoverProjects },
      { sep: true },
      { label: "New AI Handoff", icon: "sparkles", onSelect: () => navigate("/ai-handoff") },
      { label: "Start Focus Session", icon: "clock", onSelect: () => navigate("/focus") },
      { label: "Add Task / Note", icon: "tasks", onSelect: () => navigate("/notes-tasks") },
      { label: "Save Command", icon: "terminal", onSelect: () => navigate("/command-vault") },
    ]);
  });
  document.getElementById("notifBtn").addEventListener("click", async () => {
    const res = await api.get("/api/notifications");
    state.notifications = res.notifications || [];
    openModal({
      title: "Local Notifications",
      bodyHtml: state.notifications.length
        ? `<div class="list-stack">${state.notifications.map((n) => `<div class="list-row"><div><strong>${escapeHtml(n.title)}</strong><div class="muted" style="font-size:12px">${escapeHtml(n.message)}</div></div><span class="badge">${escapeHtml(n.level)}</span></div>`).join("")}</div>`
        : `<div class="muted">No notifications yet.</div>`,
      footerHtml: `<button class="btn btn-primary" type="button" data-modal-close>Done</button>`,
    });
    await api.post("/api/notifications/read", {});
    state.notifications.forEach((n) => { n.is_read = true; });
    updateTopbarIcons();
  });
  document.getElementById("refreshAllBtn").addEventListener("click", () => refreshAll(false));
  document.getElementById("themeCycleBtn").addEventListener("click", cycleTheme);
  document.addEventListener("keydown", (e) => {
    const tag = (e.target && e.target.tagName) ? e.target.tagName.toLowerCase() : "";
    const inInput = tag === "input" || tag === "textarea" || tag === "select" || e.target?.isContentEditable;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      openPalette(hooks);
    } else if ((e.ctrlKey || e.metaKey) && e.key === "/") {
      e.preventDefault();
      openShortcutsModal();
    } else if (!inInput && e.key === "?") {
      e.preventDefault();
      openShortcutsModal();
    } else if (e.altKey && e.key === "1") { e.preventDefault(); navigate("/overview"); }
    else if (e.altKey && e.key === "2") { e.preventDefault(); navigate("/projects"); }
    else if (e.altKey && e.key === "3") { e.preventDefault(); navigate("/ai-handoff"); }
    else if (e.altKey && e.key === "4") { e.preventDefault(); navigate("/focus"); }
  });
  if (window.matchMedia) {
    window.matchMedia("(prefers-color-scheme: light)").addEventListener("change", () => {
      if (state.settings.theme === "system") { applyAppearance(state.settings); updateTopbarIcons(); }
    });
  }
  window.addEventListener("hashchange", renderCurrentRoute);
  restartRefreshTimer();
}

bootstrap();
