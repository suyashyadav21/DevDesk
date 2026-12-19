/**
 * Settings & Backup Management (DevDesk v2.0).
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { ACCENT_PRESETS, applyAppearance, state } from "../state.js";
import { confirmDialog, escapeHtml, formatBytes, formatRelativeTime, toast } from "../ui.js";

const THEMES = [
  { id: "dark", label: "Dark", bg: "linear-gradient(135deg,#09090B 50%,#1C1C24 50%)" },
  { id: "oled", label: "OLED Black", bg: "linear-gradient(135deg,#000000 50%,#15151C 50%)" },
  { id: "light", label: "Warm Light", bg: "linear-gradient(135deg,#F6F5F2 50%,#FFFFFF 50%)" },
  { id: "system", label: "System", bg: "linear-gradient(135deg,#09090B 50%,#F6F5F2 50%)" },
];

const WIDGET_LABELS = {
  resume: "Resume last project",
  commit_heatmap: "Local commit activity chart",
  pinned: "Pinned projects",
  recent_projects: "Continue working list",
  attention: "Projects requiring attention",
  git_activity: "Recent workspace activity",
  pending_tasks: "Tasks & milestones preview",
  recent_handoffs: "Recent AI handoffs",
  focus_summary: "Focus today / 7d KPI",
  storage_summary: "Storage summary card",
  system_health: "System overview card",
  ai_handoff: "AI Handoff shortcut",
};

export async function renderSettings(root, hooks) {
  const s = state.settings;
  let bkpInfo = { backups: [], db_path: "", backup_dir: "" };
  try {
    bkpInfo = await api.get("/api/backups");
  } catch { /* ignore */ }

  const saveSettings = async (patch, msg = "Settings saved") => {
    try {
      const res = await api.patch("/api/settings", patch);
      state.settings = res.settings;
      applyAppearance(state.settings);
      hooks.restartRefreshTimer?.();
      toast(msg, "success");
      renderSettings(root, hooks);
    } catch (err) {
      toast(err.message, "error");
    }
  };

  const widgets = s.dashboard_widgets || {};

  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Settings</h1>
        <p class="page-subtitle">Personalize appearance, dashboard widgets, focus timer, and backups</p>
      </div>
    </div>

    <div class="settings-grid">
      <div class="card">
        <div class="card-header"><h2 class="card-title">${icon("sun", 15)}Appearance</h2></div>
        <div class="field" style="margin-bottom:14px">
          <div class="field-label">Theme</div>
          <div class="theme-cards">
            ${THEMES.map((t) => `<button type="button" class="theme-option ${s.theme === t.id ? "active" : ""}" data-theme-pick="${t.id}"><span class="theme-swatch" style="background:${t.bg}"></span><span>${escapeHtml(t.label)}</span></button>`).join("")}
          </div>
        </div>
        <div class="field">
          <div class="field-label">Accent Color</div>
          <div class="accent-swatches">
            ${ACCENT_PRESETS.map((a) => `<button type="button" class="accent-pill ${s.accent === a.id ? "active" : ""}" data-accent-pick="${a.id}"><span class="accent-dot" style="background:${a.hex}"></span><span>${escapeHtml(a.label)}</span></button>`).join("")}
            <label class="accent-pill ${s.accent === "custom" ? "active" : ""}" style="cursor:pointer">
              <input id="customAccentInput" type="color" value="${escapeHtml(s.custom_accent || "#818CF8")}" style="width:16px;height:16px;border:none;background:none;padding:0;cursor:pointer" />
              <span>Custom</span>
            </label>
          </div>
        </div>
        <div class="field" style="margin-top:14px">
          <div class="field-label">Interface Density</div>
          <div class="segmented">
            <button type="button" class="seg-btn ${s.density !== "compact" ? "active" : ""}" data-density-pick="comfortable">Comfortable</button>
            <button type="button" class="seg-btn ${s.density === "compact" ? "active" : ""}" data-density-pick="compact">Compact</button>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h2 class="card-title">${icon("settings", 15)}Workspace &amp; Focus Preferences</h2></div>
        <form id="wsSettingsForm" style="display:flex;flex-direction:column;gap:12px">
          <div class="field"><label class="field-label">Display Name</label><input id="setDisplayName" class="input" value="${escapeHtml(s.display_name || "Suyash")}" /></div>
          <div class="field"><label class="field-label">Project Discovery Directory</label><input id="setDiscoveryDir" class="input mono" value="${escapeHtml(s.discovery_dir || "C:\\Projects")}" /></div>
          <div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px">
            <div class="field"><label class="field-label">Git Refresh (sec)</label><input id="setRefresh" class="input" type="number" min="15" max="3600" value="${Number(s.refresh_interval_sec || 60)}" /></div>
            <div class="field"><label class="field-label">Focus Timer (min)</label><input id="setFocus" class="input" type="number" min="5" max="120" value="${Number(s.focus_duration_min || 25)}" /></div>
            <div class="field"><label class="field-label">Break Timer (min)</label><input id="setBreak" class="input" type="number" min="1" max="60" value="${Number(s.break_duration_min || 5)}" /></div>
          </div>
          <div style="display:flex;justify-content:flex-end"><button class="btn btn-primary" type="submit">${icon("check", 14)}Save Preferences</button></div>
        </form>
      </div>

      <div class="card">
        <div class="card-header"><h2 class="card-title">${icon("grid", 15)}Dashboard Widgets</h2></div>
        <div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px">
          ${Object.entries(WIDGET_LABELS).map(([k, lbl]) => `
            <label class="check-label"><input type="checkbox" data-wid="${k}" ${widgets[k] !== false ? "checked" : ""} />${escapeHtml(lbl)}</label>
          `).join("")}
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h2 class="card-title">${icon("database", 15)}Backups &amp; Restore</h2>
          <div style="display:flex;gap:6px">
            <button class="btn btn-sm btn-primary" type="button" id="bkpCreateBtn">${icon("plus", 12)}Create SQLite Backup</button>
            <a class="btn btn-sm" href="/api/export" download="devdesk-v2-export.json">${icon("download", 12)}Export JSON</a>
          </div>
        </div>
        <div class="muted mono" style="font-size:11px;margin-bottom:10px">DB: ${escapeHtml(bkpInfo.db_path)}</div>
        ${bkpInfo.backups.length ? `
          <div class="list-stack" style="margin-bottom:12px">
            ${bkpInfo.backups.map((b) => `
              <div class="list-row">
                <div><div class="mono" style="font-size:12px">${escapeHtml(b.filename)}</div><div class="muted" style="font-size:11px">${formatBytes(b.size_bytes)} · ${escapeHtml(formatRelativeTime(b.created_at))}</div></div>
                <button class="fav-btn" type="button" data-del-bkp="${escapeHtml(b.filename)}" title="Delete backup">${icon("trash", 13)}</button>
              </div>
            `).join("")}
          </div>
        ` : `<div class="muted" style="margin-bottom:10px">No backups created yet.</div>`}
        <div class="field">
          <label class="field-label" for="importFileInput">Restore from JSON Backup (creates automatic pre-restore backup)</label>
          <input id="importFileInput" type="file" accept=".json,application/json" class="input" style="padding:6px 10px;height:auto" />
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h2 class="card-title">${icon("info", 15)}About DevDesk</h2></div>
        <div class="list-stack">
          <div class="list-row"><span class="secondary">Version</span><span class="mono">v${escapeHtml(state.app.version)} (schema v${escapeHtml(state.app.schema_version || 2)})</span></div>
          <div class="list-row"><span class="secondary">Runtime</span><span>Local-only · 127.0.0.1 · Zero telemetry</span></div>
          <div class="list-row"><span class="secondary">License</span><span>MIT License</span></div>
        </div>
      </div>
    </div>
  `;

  root.querySelectorAll("[data-density-pick]").forEach((btn) => btn.addEventListener("click", () => saveSettings({ density: btn.getAttribute("data-density-pick") }, "Density updated")));
  root.querySelectorAll("[data-theme-pick]").forEach((btn) => btn.addEventListener("click", () => saveSettings({ theme: btn.getAttribute("data-theme-pick") }, "Theme updated")));
  root.querySelectorAll("[data-accent-pick]").forEach((btn) => btn.addEventListener("click", () => saveSettings({ accent: btn.getAttribute("data-accent-pick") }, "Accent updated")));
  root.querySelector("#customAccentInput").addEventListener("change", (e) => saveSettings({ accent: "custom", custom_accent: e.target.value }, "Custom accent applied"));

  root.querySelector("#wsSettingsForm").addEventListener("submit", (e) => {
    e.preventDefault();
    saveSettings({
      display_name: root.querySelector("#setDisplayName").value.trim(),
      discovery_dir: root.querySelector("#setDiscoveryDir").value.trim(),
      refresh_interval_sec: Number(root.querySelector("#setRefresh").value) || 60,
      focus_duration_min: Number(root.querySelector("#setFocus").value) || 25,
      break_duration_min: Number(root.querySelector("#setBreak").value) || 5,
    });
  });

  root.querySelectorAll("[data-wid]").forEach((cb) => {
    cb.addEventListener("change", () => {
      const next = { ...(state.settings.dashboard_widgets || {}), [cb.getAttribute("data-wid")]: cb.checked };
      saveSettings({ dashboard_widgets: next }, "Dashboard widgets updated");
    });
  });

  root.querySelector("#bkpCreateBtn").addEventListener("click", async () => {
    const res = await api.post("/api/backups", {});
    toast(`Backup created: ${res.backup.filename}`, "success");
    renderSettings(root, hooks);
  });

  root.querySelectorAll("[data-del-bkp]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const fn = btn.getAttribute("data-del-bkp");
      if (!(await confirmDialog({ title: "Delete backup?", message: fn, confirmLabel: "Delete", danger: true }))) return;
      await api.delete(`/api/backups/${encodeURIComponent(fn)}`);
      renderSettings(root, hooks);
    });
  });

  root.querySelector("#importFileInput").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const parsed = JSON.parse(await file.text());
      const preview = await api.post("/api/backups/preview", { payload: parsed });
      const ok = await confirmDialog({
        title: "Restore from JSON backup?",
        message: `Schema v${preview.schema_version} — ${preview.counts.projects} project(s), ${preview.counts.tasks} task(s), ${preview.counts.commands} command(s), ${preview.counts.notes} note(s). An automatic pre-restore SQLite backup will be created first.`,
        confirmLabel: "Restore Backup",
      });
      if (!ok) { e.target.value = ""; return; }
      const res = await api.post("/api/backups/restore", { payload: parsed, confirmed: true });
      toast(`Restored! Pre-restore backup: ${res.pre_restore_backup.filename}`, "success");
      hooks.reloadBootstrap?.();
    } catch (err) {
      toast(err.message, "error");
    } finally {
      e.target.value = "";
    }
  });
}
