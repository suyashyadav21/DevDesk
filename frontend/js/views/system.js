/**
 * Lightweight Windows System Monitor — stops polling when view is inactive.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { escapeHtml, formatBytes } from "../ui.js";

let sysTimer = null;
const cpuHistory = [];
const ramHistory = [];

function formatUptime(sec) {
  if (!sec && sec !== 0) return "Unavailable";
  const d = Math.floor(sec / 86400);
  const h = Math.floor((sec % 86400) / 3600);
  const m = Math.floor((sec % 3600) / 60);
  return `${d}d ${h}h ${m}m`;
}

function renderTrendBars(values, cls = "") {
  if (!values.length) return `<span class="muted" style="font-size:11px">Collecting samples…</span>`;
  return `<div style="display:flex;align-items:end;gap:3px;height:36px">${values.map((v) => `<div style="flex:1;min-width:4px;border-radius:2px;height:${Math.max(8, Math.round(v))}%;background:${cls || "var(--accent)"};opacity:0.8"></div>`).join("")}</div>`;
}

export async function renderSystem(root) {
  if (sysTimer) { window.clearInterval(sysTimer); sysTimer = null; }
  let paused = false;

  const draw = async () => {
    let s;
    try {
      s = await api.get("/api/system");
    } catch (err) {
      root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>${escapeHtml(err.message)}</span></div>`;
      return;
    }
    if (!root.querySelector("#sysHost")) {
      root.innerHTML = `<div id="sysHost"></div>`;
    }
    const host = root.querySelector("#sysHost");
    if (!host) return;

    if (typeof s.cpu_percent === "number") {
      cpuHistory.push(s.cpu_percent);
      if (cpuHistory.length > 24) cpuHistory.shift();
    }
    if (s.memory && typeof s.memory.percent === "number") {
      ramHistory.push(s.memory.percent);
      if (ramHistory.length > 24) ramHistory.shift();
    }

    host.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">System Monitor</h1>
          <p class="page-subtitle">Real local hardware metrics via Windows APIs &amp; optional nvidia-smi</p>
        </div>
        <div class="page-actions">
          <button class="btn" type="button" id="sysPauseBtn">${icon(paused ? "play" : "pause", 14)}${paused ? "Resume" : "Pause"}</button>
          <button class="btn" type="button" id="sysRefreshBtn">${icon("refresh", 14)}Sample Now</button>
        </div>
      </div>

      <section class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-top"><span>CPU Utilization</span>${icon("cpu", 15)}</div>
          <div class="kpi-value">${s.cpu_percent !== null && s.cpu_percent !== undefined ? `${s.cpu_percent}%` : "Sampling…"}</div>
          ${renderTrendBars(cpuHistory)}
        </div>
        <div class="kpi-card">
          <div class="kpi-top"><span>Memory Usage</span>${icon("hardDrive", 15)}</div>
          <div class="kpi-value">${s.memory ? `${Math.round(s.memory.percent)}%` : "Unavailable"}</div>
          <div class="muted" style="font-size:11px">${s.memory ? `${formatBytes(s.memory.used_bytes)} / ${formatBytes(s.memory.total_bytes)}` : "—"}</div>
          ${renderTrendBars(ramHistory, "var(--success)")}
        </div>
        <div class="kpi-card">
          <div class="kpi-top"><span>Disk (C:\\)</span>${icon("hardDrive", 15)}</div>
          <div class="kpi-value">${s.disk ? `${s.disk.percent}%` : "Unavailable"}</div>
          <div class="muted" style="font-size:11px">${s.disk ? `${formatBytes(s.disk.free_bytes)} free of ${formatBytes(s.disk.total_bytes)}` : "—"}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-top"><span>System Uptime</span>${icon("clock", 15)}</div>
          <div class="kpi-value" style="font-size:20px">${formatUptime(s.uptime_sec)}</div>
          <div class="muted" style="font-size:11px">DevDesk RAM: ${s.devdesk_memory_bytes ? formatBytes(s.devdesk_memory_bytes) : "—"}</div>
        </div>
      </section>

      <div class="bento-grid">
        <div class="card span-6">
          <div class="card-header"><h2 class="card-title">${icon("cpu", 15)}NVIDIA GPU (Optional)</h2></div>
          ${s.gpu ? `
            <div class="list-stack">
              <div class="list-row"><span class="secondary">Device</span><strong>${escapeHtml(s.gpu.name)}</strong></div>
              <div class="list-row"><span class="secondary">Utilization</span><span class="mono">${s.gpu.utilization_percent}%</span></div>
              <div class="list-row"><span class="secondary">VRAM Used</span><span class="mono">${Math.round(s.gpu.memory_used_mb)} MB / ${Math.round(s.gpu.memory_total_mb)} MB</span></div>
            </div>
          ` : `<div class="muted">NVIDIA GPU telemetry unavailable (<code>nvidia-smi</code> not detected or returned no data).</div>`}
        </div>

        <div class="card span-6">
          <div class="card-header"><h2 class="card-title">${icon("info", 15)}Power &amp; Battery</h2></div>
          ${s.battery && s.battery.present ? `
            <div class="list-stack">
              <div class="list-row"><span class="secondary">Charge Level</span><span class="mono">${s.battery.percent !== null ? `${s.battery.percent}%` : "Unknown"}</span></div>
              <div class="list-row"><span class="secondary">AC Power</span><span class="badge ${s.battery.charging ? "badge-success" : ""}">${s.battery.charging ? "Plugged in" : "On battery"}</span></div>
            </div>
          ` : `<div class="muted">No battery detected (or running on AC desktop power).</div>`}
        </div>
      </div>
    `;

    host.querySelector("#sysPauseBtn").addEventListener("click", () => {
      paused = !paused;
      draw();
    });
    host.querySelector("#sysRefreshBtn").addEventListener("click", () => draw());
  };

  await draw();
  sysTimer = window.setInterval(() => {
    if (!document.getElementById("sysHost")) {
      window.clearInterval(sysTimer);
      sysTimer = null;
      return;
    }
    if (!paused) draw();
  }, 3000);
}
