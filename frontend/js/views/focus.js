/**
 * Productivity & Focus Mode — explicit, timestamp-based work sessions.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { state } from "../state.js";
import { escapeHtml, formatCompactDuration, formatDuration, formatRelativeTime, toast } from "../ui.js";

let tickInterval = null;

function stopLocalTick() {
  if (tickInterval) {
    window.clearInterval(tickInterval);
    tickInterval = null;
  }
}

export async function renderFocus(root, hooks) {
  stopLocalTick();
  let data;
  try {
    data = await api.get("/api/sessions");
  } catch (err) {
    root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>${escapeHtml(err.message)}</span></div>`;
    return;
  }

  let active = data.active;
  let sessions = data.sessions || [];
  let totals = data.totals || { today_sec: 0, week_sec: 0, session_count: 0, by_project: [] };
  state.activeSession = active;
  hooks.updateActiveFocusPill?.();

  const computeLiveSec = (s) => {
    if (!s) return 0;
    const base = Number(s.accumulated_sec || 0);
    if (s.status === "running" && s.last_resumed_at) {
      const diff = Math.floor((Date.now() - Date.parse(s.last_resumed_at)) / 1000);
      return Math.max(0, base + diff);
    }
    return base;
  };

  const draw = () => {
    const liveSec = computeLiveSec(active);
    const remaining = active && active.planned_duration_sec > 0 ? Math.max(0, active.planned_duration_sec - liveSec) : null;

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">Focus Mode</h1>
          <p class="page-subtitle">Explicit, timestamp-based work sessions persisted across restarts</p>
        </div>
      </div>

      <section class="kpi-grid">
        <div class="kpi-card"><div class="kpi-top"><span>Today</span>${icon("clock", 15)}</div><div class="kpi-value">${formatCompactDuration(totals.today_sec)}</div></div>
        <div class="kpi-card"><div class="kpi-top"><span>Last 7 Days</span>${icon("barChart", 15)}</div><div class="kpi-value">${formatCompactDuration(totals.week_sec)}</div></div>
        <div class="kpi-card"><div class="kpi-top"><span>Total Sessions</span>${icon("check", 15)}</div><div class="kpi-value">${totals.session_count}</div></div>
        <div class="kpi-card"><div class="kpi-top"><span>Active Mode</span>${icon("play", 15)}</div><div class="kpi-value" style="font-size:18px;text-transform:capitalize">${active ? escapeHtml(active.mode) : "Idle"}</div></div>
      </section>

      <div class="bento-grid">
        <div class="card span-6">
          <div class="card-header"><h2 class="card-title">${icon("clock", 15)}Session Timer</h2></div>
          ${active ? `
            <div style="text-align:center">
              <div class="badge badge-accent">${escapeHtml(active.project_name || "General")} · ${escapeHtml(active.status)}</div>
              <div id="focusTimerDisplay" class="timer-display">${formatDuration(remaining !== null ? remaining : liveSec)}</div>
              <div class="secondary" style="margin-bottom:14px">${escapeHtml(active.objective || "Focused work session")}</div>
              <div style="display:flex;justify-content:center;gap:8px">
                ${active.status === "running"
                  ? `<button class="btn" type="button" id="sessPauseBtn">${icon("pause", 14)}Pause</button>`
                  : `<button class="btn btn-primary" type="button" id="sessResumeBtn">${icon("play", 14)}Resume</button>`}
                <button class="btn btn-danger" type="button" id="sessFinishBtn">${icon("square", 14)}Finish</button>
              </div>
              <div class="field" style="margin-top:14px;text-align:left">
                <label class="field-label" for="sessFinishNote">Session notes</label>
                <textarea id="sessFinishNote" class="textarea" style="min-height:60px" placeholder="Capture outcomes or next step before finishing…">${escapeHtml(active.notes || "")}</textarea>
              </div>
            </div>
          ` : `
            <form id="startSessForm" style="display:flex;flex-direction:column;gap:12px">
              <div class="field">
                <label class="field-label" for="ssProj">Project</label>
                <select id="ssProj" class="select">
                  <option value="">General (no project)</option>
                  ${state.projects.map((p) => `<option value="${p.id}">${escapeHtml(p.name)}</option>`).join("")}
                </select>
              </div>
              <div class="field">
                <label class="field-label" for="ssObj">Session Objective</label>
                <input id="ssObj" class="input" placeholder="What are you focusing on?" />
              </div>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
                <div class="field">
                  <label class="field-label" for="ssMode">Mode</label>
                  <select id="ssMode" class="select">
                    <option value="focus">Focus timer (${state.settings.focus_duration_min || 25}m)</option>
                    <option value="stopwatch">Stopwatch</option>
                    <option value="break">Break timer (${state.settings.break_duration_min || 5}m)</option>
                  </select>
                </div>
                <div class="field">
                  <label class="field-label" for="ssMin">Duration (min)</label>
                  <input id="ssMin" class="input" type="number" min="1" max="180" value="${state.settings.focus_duration_min || 25}" />
                </div>
              </div>
              <button class="btn btn-primary" type="submit">${icon("play", 14)}Start Session</button>
            </form>
          `}
        </div>

        <div class="card span-6">
          <div class="card-header"><h2 class="card-title">${icon("barChart", 15)}Focus Time by Project</h2></div>
          ${totals.by_project.length ? `
            <div class="list-stack">
              ${totals.by_project.map((item) => {
                const max = Math.max(...totals.by_project.map((x) => x.seconds), 1);
                const pct = Math.max(4, Math.round((item.seconds / max) * 100));
                return `
                  <div class="bar-row">
                    <span class="truncate">${escapeHtml(item.project)}</span>
                    <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
                    <span class="mono muted" style="text-align:right;font-size:11px">${formatCompactDuration(item.seconds)}</span>
                  </div>
                `;
              }).join("")}
            </div>
          ` : `<div class="muted">Complete a session to see per-project time tracking.</div>`}
        </div>

        <div class="card span-12">
          <div class="card-header"><h2 class="card-title">${icon("clock", 15)}Recent Session History</h2></div>
          ${sessions.length ? `
            <div class="list-stack">
              ${sessions.map((s) => `
                <div class="list-row">
                  <div class="list-row-main">
                    <div class="list-row-title">
                      <span>${escapeHtml(s.objective || "Work session")}</span>
                      <span class="badge">${escapeHtml(s.project_name || "General")}</span>
                      <span class="badge">${escapeHtml(s.mode)}</span>
                    </div>
                    <div class="list-row-sub">${escapeHtml(formatRelativeTime(s.started_at))} ${s.notes ? `· ${escapeHtml(s.notes.slice(0, 70))}` : ""}</div>
                  </div>
                  <div style="display:flex;align-items:center;gap:8px">
                    <span class="mono" style="font-size:12px">${formatCompactDuration(s.elapsed_sec)}</span>
                    <button class="fav-btn" type="button" data-del-sess="${s.id}" title="Delete">${icon("trash", 13)}</button>
                  </div>
                </div>
              `).join("")}
            </div>
          ` : `<div class="muted">No recorded work sessions yet.</div>`}
        </div>
      </div>
    `;

    root.querySelector("#startSessForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const mode = root.querySelector("#ssMode").value;
      const mins = Number(root.querySelector("#ssMin").value) || 25;
      const res = await api.post("/api/sessions/start", {
        project_id: root.querySelector("#ssProj").value || null,
        objective: root.querySelector("#ssObj").value.trim(),
        mode,
        planned_duration_sec: mode === "stopwatch" ? 0 : mins * 60,
      });
      active = res.session;
      state.activeSession = active;
      hooks.updateActiveFocusPill?.();
      toast("Focus session started", "success");
      renderFocus(root, hooks);
    });

    root.querySelector("#sessPauseBtn")?.addEventListener("click", async () => {
      await api.post(`/api/sessions/${active.id}/pause`, {});
      renderFocus(root, hooks);
    });
    root.querySelector("#sessResumeBtn")?.addEventListener("click", async () => {
      await api.post(`/api/sessions/${active.id}/resume`, {});
      renderFocus(root, hooks);
    });
    root.querySelector("#sessFinishBtn")?.addEventListener("click", async () => {
      const notes = root.querySelector("#sessFinishNote")?.value || "";
      await api.post(`/api/sessions/${active.id}/finish`, { notes });
      toast("Session finished and saved", "success");
      renderFocus(root, hooks);
    });
    root.querySelectorAll("[data-del-sess]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await api.delete(`/api/sessions/${btn.getAttribute("data-del-sess")}`);
        renderFocus(root, hooks);
      });
    });

    stopLocalTick();
    if (active && active.status === "running") {
      tickInterval = window.setInterval(() => {
        const el = document.getElementById("focusTimerDisplay");
        if (!el) { stopLocalTick(); return; }
        const sec = computeLiveSec(active);
        const rem = active.planned_duration_sec > 0 ? Math.max(0, active.planned_duration_sec - sec) : null;
        el.textContent = formatDuration(rem !== null ? rem : sec);
      }, 1000);
    }
  };

  draw();
}
