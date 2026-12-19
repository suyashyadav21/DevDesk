/**
 * Application state, accent/theme engine, and hash router for DevDesk v2.0.
 */

export const ACCENT_PRESETS = [
  { id: "indigo", label: "Indigo", hex: "#818CF8" },
  { id: "violet", label: "Violet", hex: "#A78BFA" },
  { id: "ocean", label: "Ocean blue", hex: "#38BDF8" },
  { id: "emerald", label: "Emerald", hex: "#34D399" },
  { id: "rose", label: "Rose", hex: "#FB7185" },
  { id: "amber", label: "Amber", hex: "#FBBF24" },
  { id: "monochrome", label: "Monochrome", hex: "#E4E4E7" },
];

export const state = {
  app: { name: "DevDesk", version: "3.7.0", schema_version: 5 },
  settings: {
    display_name: "Suyash",
    discovery_dir: "C:\\Projects",
    theme: "dark",
    accent: "indigo",
    custom_accent: "#818CF8",
    density: "comfortable",
    refresh_interval_sec: 60,
    sysmon_interval_sec: 3,
    sidebar_collapsed: false,
    focus_duration_min: 25,
    break_duration_min: 5,
    focus_sound: true,
    backup_retention_count: 10,
    dashboard_widgets: {},
    dashboard_widget_order: [],
  },
  projects: [],
  tasks: [],
  commands: [],
  milestones: [],
  notes: [],
  notifications: [],
  activeSession: null,
  agentProfiles: [],
  handoffTypes: [],
  route: { view: "overview", param: null },
  projectViewMode: localStorage.getItem("devdesk_project_view") || "grid",
  activeProjectTab: "overview",
  syncing: false,
};

function hexToRgb(hex) {
  const clean = (hex || "#818CF8").replace("#", "");
  if (clean.length !== 6) return { r: 129, g: 140, b: 248 };
  return {
    r: parseInt(clean.slice(0, 2), 16),
    g: parseInt(clean.slice(2, 4), 16),
    b: parseInt(clean.slice(4, 6), 16),
  };
}

function relativeLuminance({ r, g, b }) {
  const toLin = (c) => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  };
  return 0.2126 * toLin(r) + 0.7152 * toLin(g) + 0.0722 * toLin(b);
}

export function getAccessibleForeground(hex) {
  return relativeLuminance(hexToRgb(hex)) > 0.38 ? "#09090B" : "#FAFAFA";
}

export function resolveEffectiveTheme(themeSetting) {
  if (themeSetting === "system") {
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches
      ? "light"
      : "dark";
  }
  return ["dark", "oled", "light"].includes(themeSetting) ? themeSetting : "dark";
}

export function resolveAccentHex(settings = state.settings) {
  if (settings.accent === "custom") {
    return /^#[0-9a-fA-F]{6}$/.test(settings.custom_accent || "")
      ? settings.custom_accent
      : "#818CF8";
  }
  const found = ACCENT_PRESETS.find((p) => p.id === settings.accent);
  let hex = found ? found.hex : "#818CF8";
  if (settings.accent === "monochrome" && resolveEffectiveTheme(settings.theme) === "light") {
    hex = "#18181B";
  }
  return hex;
}

export function applyAppearance(settings = state.settings) {
  const effectiveTheme = resolveEffectiveTheme(settings.theme);
  document.documentElement.setAttribute("data-theme", effectiveTheme);
  document.documentElement.setAttribute("data-density", settings.density === "compact" ? "compact" : "comfortable");
  const accentHex = resolveAccentHex(settings);
  const root = document.documentElement.style;
  root.setProperty("--accent", accentHex);
  root.setProperty("--accent-fg", getAccessibleForeground(accentHex));
  const shell = document.getElementById("app");
  if (shell) shell.classList.toggle("sidebar-collapsed", Boolean(settings.sidebar_collapsed));
}

export function deterministicColor(name) {
  const palette = ["#6366F1", "#8B5CF6", "#0EA5E9", "#10B981", "#F43F5E", "#F59E0B", "#14B8A6", "#EC4899"];
  let hash = 0;
  const s = String(name || "P");
  for (let i = 0; i < s.length; i++) hash = ((hash << 5) - hash + s.charCodeAt(i)) | 0;
  return palette[Math.abs(hash) % palette.length];
}

export function parseHash() {
  const raw = (window.location.hash || "#/overview").replace(/^#\/?/, "");
  const [viewRaw, param] = raw.split("/");
  const valid = new Set([
    "overview",
    "projects",
    "project",
    "git-activity",
    "command-vault",
    "snippets",
    "knowledge",
    "journal",
    "notes-tasks",
    "ai-handoff",
    "ai-context",
    "ai-agents",
    "ai-quotas",
    "ai-workflows",
    "ai-planner",
    "launcher",
    "environment",
    "dependencies",
    "intelligence",
    "explorer",
    "activity",
    "diagnostics",
    "focus",
    "storage",
    "system",
    "portfolio",
    "analytics",
    "settings",
  ]);
  if (!viewRaw || !valid.has(viewRaw)) return { view: "overview", param: null };
  if (viewRaw === "ai-context") return { view: "ai-handoff", param: param || null };
  return { view: viewRaw, param: param || null };
}

export function navigate(path) {
  if (!path.startsWith("#")) path = `#${path.startsWith("/") ? path : "/" + path}`;
  if (window.location.hash === path) {
    window.dispatchEvent(new HashChangeEvent("hashchange"));
  } else {
    window.location.hash = path;
  }
}
