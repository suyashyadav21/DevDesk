/**
 * Focus Mode (DevDesk v2.1) — animated SVG circular countdown, presets,
 * distraction-free mode, optional Web Audio chime, timestamp-based persistence.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { state } from "../state.js";
import { escapeHtml, formatCompactDuration, formatDuration, formatRelativeTime, toast } from "../ui.js";

let tickInterval = null;
const RING_RADIUS = 92;
const RING_CIRC = 2 * Math.PI * RING_RADIUS;

function stopLocalTick() {
  if (tickInterval) { window.clearInterval(tickInterval); tickInterval = null; }
}

function playCompletionChime() {
  if (state.settings.focus_sound === false) return;
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    [523.25, 659.25, 783.99].forEach((freq, i) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.08, ctx.currentTime + i * 0.14);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + i * 0.14 + 0.5);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(ctx.currentTime + i * 0.14);
      osc.stop(ctx.currentTime + i * 0.14 + 0.52);
    });
  } catch { /* ignore audio blocks */ }
}

export async function renderFocus(root, hooks) {
  stopLocalTick();
  let data;
  try { data = await api.get("/api/sessions"); }
  catch (err) { root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>${escapeHtml(err.message)}</span></div>`; return; }

  let active = data.active;
  let sessions = data.sessions || [];
  let totals = data.totals || { today_sec: 0, week_sec: 0, session_count: 0, by_project: [] };
  let distractionFree = false;
  let chimePlayed = false;
  state.activeSession = active;
  hooks.updateActiveFocusPill?.();

  const computeLiveSec = (s) => {
    if (!s) return 0;
    const base = Number(s.accumulated_sec || 0);
    if (s.status === "running" && s.last_resumed_at) {
      return Math.max(0, base + Math.floor((Date.now() - Date.parse(s.last_resumed_at)) / 1000));
    }
    return base;
  };

  const computeOffset = (s, liveSec) => {
    if (!s || !s.planned_duration_sec) return RING_CIRC * (1 - ((liveSec % 60) / 60));
    const ratio = Math.min(1, Math.max(0, liveSec / s.planned_duration_sec));
    return RING_CIRC * (1 - ratio);
  };

  const draw = () => {
    const liveSec = computeLiveSec(active);
    const remaining = active && active.planned_duration_sec > 0 ? Math.max(0, active.planned_duration_sec - liveSec) : null;
    const offset = computeOffset(active, liveSec);

    if (distractionFree && active) {
      root.innerHTML = `
        <div class="distraction-free" style="align-items:center;justify-content:center;gap:16px">
          <span class="badge badge-accent">${escapeHtml(active.project_name || "General")} · ${escapeHtml(active.mode)}</span>
          <div class="focus-ring-wrap" style="transform:scale(1.15)">
            <svg class="focus-ring-svg" viewBox="0 0 210 210">
              <circle class="focus-ring-track" cx="105" cy="105" r="${RING_RADIUS}" />
              <circle id="focusRingArc" class="focus-ring-progress" cx="105" cy="105" r="${RING_RADIUS}" stroke-dasharray="${RING_CIRC}" stroke-dashoffset="${offset}" />
            </svg>
            <div class="focus-ring-center">
              <div id="focusTimerDisplay" class="focus-ring-time">${formatDuration(remaining !== null ? remaining : liveSec)}</div>
              <div class="muted" style="font-size:11px;text-transform:uppercase;letter-spacing:0.06em">${escapeHtml(active.status)}</div>
            </div>
          </div>
          <div style="font-size:15px;color:var(--text-secondary)">${escapeHtml(active.objective || "Focused work session")}</div>
          <div style="display:flex;gap:8px;margin-top:8px">
            ${active.status === "running"
              ? `<button class="btn" type="button" id="sessPauseBtn">${icon("pause", 14)}Pause</button>`
              : `<button class="btn btn-primary" type="button" id="sessResumeBtn">${icon("play", 14)}Resume</button>`}
            <button class="btn btn-danger" type="button" id="sessFinishBtn">${icon("square", 14)}Finish</button>
            <button class="btn btn-ghost" type="button" id="sessExitDfBtn">Exit Focus View</button>
          </div>
        </div>
      `;
    } else {
      root.innerHTML = `
        <div class="page-header">
          <div>
            <h1 class="page-title">Focus Mode</h1>
            <p class="page-subtitle">Timestamp-based work sessions with SVG progress ring &amp; persistent timers</p>
          </div>
          ${active ? `<div class="page-actions"><button class="btn btn-sm" type="button" id="sessDfBtn">Distraction-Free</button></div>` : ""}
        </div>

        <section class="kpi-grid">
          <div class="kpi-card"><div class="kpi-top"><span>Today</span>${icon("clock", 15)}</div><div class="kpi-value">${formatCompactDuration(totals.today_sec)}</div></div>
          <div class="kpi-card"><div class="kpi-top"><span>Last 7 Days</span>${icon("barChart", 15)}</div><div class="kpi-value">${formatCompactDuration(totals.week_sec)}</div></div>
          <div class="kpi-card"><div class="kpi-top"><span>Sessions</span>${icon("check", 15)}</div><div class="kpi-value">${totals.session_count}</div></div>
          <div class="kpi-card"><div class="kpi-top"><span>Status</span>${icon("play", 15)}</div><div class="kpi-value" style="font-size:18px;text-transform:capitalize">${active ? escapeHtml(active.status) : "Idle"}</div></div>
        </section>

        <div class="bento-grid">
          <div class="card span-6">
            <div class="card-header"><h2 class="card-title">${icon("clock", 15)}Timer</h2></div>
            ${active ? `
              <div style="text-align:center">
                <div class="badge badge-accent">${escapeHtml(active.project_name || "General")} · ${escapeHtml(active.mode)}</div>
                <div class="focus-ring-wrap">
                  <svg class="focus-ring-svg" viewBox="0 0 210 210">
                    <circle class="focus-ring-track" cx="105" cy="105" r="${RING_RADIUS}" />
                    <circle id="focusRingArc" class="focus-ring-progress" cx="105" cy="105" r="${RING_RADIUS}" stroke-dasharray="${RING_CIRC}" stroke-dashoffset="${offset}" />
                  </svg>
                  <div class="focus-ring-center">
                    <div id="focusTimerDisplay" class="focus-ring-time">${formatDuration(remaining !== null ? remaining : liveSec)}</div>
                    <div class="muted" style="font-size:11px;text-transform:uppercase">${escapeHtml(active.status)}</div>
                  </div>
                </div>
                <div class="secondary" style="margin-bottom:12px">${escapeHtml(active.objective || "Focused work session")}</div>
                <div style="display:flex;justify-content:center;gap:8px;flex-wrap:wrap">
                  ${active.status === "running"
                    ? `<button class="btn" type="button" id="sessPauseBtn">${icon("pause", 14)}Pause</button>`
                    : `<button class="btn btn-primary" type="button" id="sessResumeBtn">${icon("play", 14)}Resume</button>`}
                  <button class="btn btn-primary" type="button" id="sessFinishBtn">${icon("check", 14)}Finish</button>
                  <button class="btn btn-danger" type="button" id="sessCancelBtn">${icon("x", 14)}Cancel</button>
                </div>
                <div class="field" style="margin-top:12px;text-align:left">
                  <label class="field-label">Session notes</label>
                  <textarea id="sessFinishNote" class="textarea" style="min-height:56px" placeholder="Capture outcomes before finishing…">${escapeHtml(active.notes || "")}</textarea>
                </div>
              </div>
            ` : `
              <form id="startSessForm" style="display:flex;flex-direction:column;gap:12px">
                <div class="field"><label class="field-label">Project</label><select id="ssProj" class="select"><option value="">General</option>${state.projects.map((p) => `<option value="${p.id}">${escapeHtml(p.name)}</option>`).join("")}</select></div>
                <div class="field"><label class="field-label">Objective</label><input id="ssObj" class="input" placeholder="What are you focusing on?" /></div>
                <div style="display:flex;gap:6px;flex-wrap:wrap">
                  <button class="btn btn-sm" type="button" data-preset="15">15m</button>
                  <button class="btn btn-sm" type="button" data-preset="25">25m</button>
                  <button class="btn btn-sm" type="button" data-preset="50">50m</button>
                  <button class="btn btn-sm" type="button" data-preset="90">90m</button>
                </div>
                <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
                  <div class="field"><label class="field-label">Mode</label><select id="ssMode" class="select"><option value="focus">Focus timer</option><option value="stopwatch">Stopwatch</option><option value="break">Break timer</option></select></div>
                  <div class="field"><label class="field-label">Duration (min)</label><input id="ssMin" class="input" type="number" min="1" max="180" value="${state.settings.focus_duration_min || 25}" /></div>
                </div>
                <button class="btn btn-primary" type="submit">${icon("play", 14)}Start Session</button>
              </form>
            `}
          </div>

          <div class="card span-6">
            <div class="card-header"><h2 class="card-title">${icon("barChart", 15)}Focus Time by Project</h2></div>
            ${totals.by_project.length ? `<div class="list-stack">${totals.by_project.map((item) => {
              const max = Math.max(...totals.by_project.map((x) => x.seconds), 1);
              return `<div class="bar-row"><span class="truncate">${escapeHtml(item.project)}</span><div class="progress-track"><div class="progress-fill" style="width:${Math.max(4, Math.round((item.seconds / max) * 100))}%"></div></div><span class="mono muted" style="text-align:right;font-size:11px">${formatCompactDuration(item.seconds)}</span></div>`;
            }).join("")}</div>` : `<div class="muted">Complete a session to see per-project time tracking.</div>`}
          </div>

          <div class="card span-12">
            <div class="card-header"><h2 class="card-title">${icon("clock", 15)}Session History</h2></div>
            ${sessions.length ? `<div class="list-stack">${sessions.map((s) => `
              <div class="list-row">
                <div class="list-row-main">
                  <div class="list-row-title"><span>${escapeHtml(s.objective || "Work session")}</span><span class="badge">${escapeHtml(s.project_name || "General")}</span><span class="badge">${escapeHtml(s.mode)}</span></div>
                  <div class="list-row-sub">${escapeHtml(formatRelativeTime(s.started_at))} ${s.notes ? `· ${escapeHtml(s.notes.slice(0, 70))}` : ""}</div>
                </div>
                <div style="display:flex;align-items:center;gap:8px"><span class="mono" style="font-size:12px">${formatCompactDuration(s.elapsed_sec)}</span><button class="fav-btn" type="button" data-del-sess="${s.id}">${icon("trash", 13)}</button></div>
              </div>
            `).join("")}</div>` : `<div class="muted">No work sessions recorded yet.</div>`}
          </div>
        </div>
      `;
    }

    root.querySelectorAll("[data-preset]").forEach((btn) => btn.addEventListener("click", () => {
      root.querySelector("#ssMin").value = btn.getAttribute("data-preset");
      root.querySelector("#ssMode").value = "focus";
    }));
    root.querySelector("#sessDfBtn")?.addEventListener("click", () => { distractionFree = true; draw(); });
    root.querySelector("#sessExitDfBtn")?.addEventListener("click", () => { distractionFree = false; draw(); });
    root.querySelector("#startSessForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const mode = root.querySelector("#ssMode").value;
      const mins = Number(root.querySelector("#ssMin").value) || 25;
      const res = await api.post("/api/sessions/start", { project_id: root.querySelector("#ssProj").value || null, objective: root.querySelector("#ssObj").value.trim(), mode, planned_duration_sec: mode === "stopwatch" ? 0 : mins * 60 });
      active = res.session; state.activeSession = active; chimePlayed = false;
      hooks.updateActiveFocusPill?.(); toast("Focus session started", "success"); renderFocus(root, hooks);
    });
    root.querySelector("#sessPauseBtn")?.addEventListener("click", async () => { await api.post(`/api/sessions/${active.id}/pause`, {}); renderFocus(root, hooks); });
    root.querySelector("#sessResumeBtn")?.addEventListener("click", async () => { await api.post(`/api/sessions/${active.id}/resume`, {}); renderFocus(root, hooks); });
    root.querySelector("#sessFinishBtn")?.addEventListener("click", async () => {
      await api.post(`/api/sessions/${active.id}/finish`, { notes: root.querySelector("#sessFinishNote")?.value || "" });
      distractionFree = false; toast("Session finished", "success"); renderFocus(root, hooks);
    });
    root.querySelector("#sessCancelBtn")?.addEventListener("click", async () => {
      await api.delete(`/api/sessions/${active.id}`);
      distractionFree = false; toast("Session discarded", "info"); renderFocus(root, hooks);
    });
    root.querySelectorAll("[data-del-sess]").forEach((btn) => btn.addEventListener("click", async () => { await api.delete(`/api/sessions/${btn.getAttribute("data-del-sess")}`); renderFocus(root, hooks); }));

    stopLocalTick();
    if (active && active.status === "running") {
      tickInterval = window.setInterval(() => {
        const el = document.getElementById("focusTimerDisplay");
        const arc = document.getElementById("focusRingArc");
        if (!el) { stopLocalTick(); return; }
        const sec = computeLiveSec(active);
        const rem = active.planned_duration_sec > 0 ? Math.max(0, active.planned_duration_sec - sec) : null;
        el.textContent = formatDuration(rem !== null ? rem : sec);
        if (arc) arc.setAttribute("stroke-dashoffset", String(computeOffset(active, sec)));
        if (rem === 0 && !chimePlayed) {
          chimePlayed = true;
          playCompletionChime();
          toast("Timer complete!", "success", 5000);
        }
      }, 1000);
    }
  };

  draw();
}
