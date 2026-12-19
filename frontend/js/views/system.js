/**
 * System Monitor (DevDesk v2.1) — SVG sparkline charts, GPU temp, fixed
 * DevDesk process RAM & CPU%, hardware summary, bounded sampling interval.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { state } from "../state.js";
import { escapeHtml, formatBytes } from "../ui.js";

let sysTimer = null;
const cpuHistory = [];
const ramHistory = [];
const gpuHistory = [];

function formatUptime(sec) {
  if (!sec && sec !== 0) return "Unavailable";
  const d = Math.floor(sec / 86400);
  const h = Math.floor((sec % 86400) / 3600);
  const m = Math.floor((sec % 3600) / 60);
  return `${d}d ${h}h ${m}m`;
}

function renderSparkline(values, color = "var(--accent)") {
  if (values.length < 2) return `<div class="muted" style="font-size:11px;height:44px;display:flex;align-items:center">Collecting samples…</div>`;
  const w = 220;
  const h = 44;
  const step = w / Math.max(1, values.length - 1);
  const pts = values.map((v, i) => `${(i * step).toFixed(1)},${(h - (Math.max(0, Math.min(100, v)) / 100) * (h - 6) - 3).toFixed(1)}`).join(" ");
  const area = `0,${h} ${pts} ${w},${h}`;
  return `
    <svg class="spark-svg" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true">
      <polygon points="${area}" fill="${color}" opacity="0.14"></polygon>
      <polyline points="${pts}" fill="none" stroke="${color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"></polyline>
    </svg>
  `;
}

export async function renderSystem(root) {
  if (sysTimer) { window.clearInterval(sysTimer); sysTimer = null; }
  let paused = false;
  let intervalSec = Math.max(2, Number(state.settings.sysmon_interval_sec || 3));

  const draw = async () => {
    let s;
    try { s = await api.get("/api/system"); }
    catch (err) { root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>${escapeHtml(err.message)}</span></div>`; return; }
    if (!root.querySelector("#sysHost")) root.innerHTML = `<div id="sysHost"></div>`;
    const host = root.querySelector("#sysHost");
    if (!host) return;

    if (typeof s.cpu_percent === "number") { cpuHistory.push(s.cpu_percent); if (cpuHistory.length > 32) cpuHistory.shift(); }
    if (s.memory && typeof s.memory.percent === "number") { ramHistory.push(s.memory.percent); if (ramHistory.length > 32) ramHistory.shift(); }
    if (s.gpu && typeof s.gpu.utilization_percent === "number") { gpuHistory.push(s.gpu.utilization_percent); if (gpuHistory.length > 32) gpuHistory.shift(); }
    const hw = s.hardware || {};

    host.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">System Monitor</h1>
          <p class="page-subtitle">Real local hardware metrics via Windows APIs &amp; optional nvidia-smi · Updated ${new Date(s.timestamp * 1000).toLocaleTimeString()}</p>
        </div>
        <div class="page-actions">
          <select id="sysIntSel" class="select" style="width:110px">
            ${[2, 3, 5, 10].map((v) => `<option value="${v}" ${intervalSec === v ? "selected" : ""}>Every ${v}s</option>`).join("")}
          </select>
          <button class="btn" type="button" id="sysPauseBtn">${icon(paused ? "play" : "pause", 14)}${paused ? "Resume" : "Pause"}</button>
          <button class="btn" type="button" id="sysRefreshBtn">${icon("refresh", 14)}Sample</button>
        </div>
      </div>

      <section class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-top"><span>CPU Utilization</span>${icon("cpu", 15)}</div>
          <div class="kpi-value">${s.cpu_percent !== null && s.cpu_percent !== undefined ? `${s.cpu_percent}%` : "Sampling…"}</div>
          ${renderSparkline(cpuHistory, "var(--accent)")}
        </div>
        <div class="kpi-card">
          <div class="kpi-top"><span>RAM Usage</span>${icon("hardDrive", 15)}</div>
          <div class="kpi-value">${s.memory ? `${Math.round(s.memory.percent)}%` : "Unavailable"}</div>
          <div class="muted" style="font-size:11px">${s.memory ? `${formatBytes(s.memory.used_bytes)} / ${formatBytes(s.memory.total_bytes)}` : "—"}</div>
          ${renderSparkline(ramHistory, "var(--success)")}
        </div>
        <div class="kpi-card">
          <div class="kpi-top"><span>Disk (C:\\)</span>${icon("hardDrive", 15)}</div>
          <div class="kpi-value">${s.disk ? `${s.disk.percent}%` : "Unavailable"}</div>
          <div class="progress-track" style="margin:6px 0"><div class="progress-fill ${s.disk?.percent > 85 ? "error" : "warning"}" style="width:${s.disk?.percent || 0}%"></div></div>
          <div class="muted" style="font-size:11px">${s.disk ? `${formatBytes(s.disk.free_bytes)} free of ${formatBytes(s.disk.total_bytes)}` : "—"}</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-top"><span>DevDesk Process</span>${icon("info", 15)}</div>
          <div class="kpi-value" style="font-size:20px">${s.devdesk_memory_bytes ? formatBytes(s.devdesk_memory_bytes) : "Unavailable"}</div>
          <div class="muted" style="font-size:11px">CPU: ${s.devdesk_cpu_percent !== null && s.devdesk_cpu_percent !== undefined ? `${s.devdesk_cpu_percent}%` : "sampling…"}</div>
          <div class="muted" style="font-size:11px">Uptime: ${formatUptime(s.uptime_sec)}</div>
        </div>
      </section>

      <div class="bento-grid">
        <div class="card span-6">
          <div class="card-header"><h2 class="card-title">${icon("cpu", 15)}NVIDIA GPU</h2>${s.gpu?.temperature_c !== null && s.gpu?.temperature_c !== undefined ? `<span class="badge">${Math.round(s.gpu.temperature_c)}°C</span>` : ""}</div>
          ${s.gpu ? `
            <div class="list-stack" style="margin-bottom:8px">
              <div class="list-row"><span class="secondary">Device</span><strong>${escapeHtml(s.gpu.name)}</strong></div>
              <div class="list-row"><span class="secondary">Utilization</span><span class="mono">${s.gpu.utilization_percent}%</span></div>
              <div class="list-row"><span class="secondary">VRAM Used</span><span class="mono">${Math.round(s.gpu.memory_used_mb)} MB / ${Math.round(s.gpu.memory_total_mb)} MB</span></div>
            </div>
            ${renderSparkline(gpuHistory, "var(--warning)")}
          ` : `<div class="muted">NVIDIA GPU telemetry unavailable (<code>nvidia-smi</code> not detected).</div>`}
        </div>

        <div class="card span-6">
          <div class="card-header"><h2 class="card-title">${icon("info", 15)}Hardware &amp; Power</h2></div>
          <div class="list-stack">
            <div class="list-row"><span class="secondary">OS</span><span class="mono">${escapeHtml(hw.os || "Windows")} (${escapeHtml(hw.architecture || "")})</span></div>
            <div class="list-row"><span class="secondary">Logical Cores</span><span class="mono">${hw.cpu_cores || "—"}</span></div>
            <div class="list-row"><span class="secondary">Python Runtime</span><span class="mono">${escapeHtml(hw.python_version || "—")}</span></div>
            <div class="list-row"><span class="secondary">Battery</span><span>${s.battery?.present ? `${s.battery.percent ?? "?"}% · ${s.battery.charging ? "Charging / AC" : "On battery"}` : "Desktop / No battery"}</span></div>
          </div>
        </div>
      </div>
    `;

    host.querySelector("#sysPauseBtn").addEventListener("click", () => { paused = !paused; draw(); });
    host.querySelector("#sysRefreshBtn").addEventListener("click", () => draw());
    host.querySelector("#sysIntSel").addEventListener("change", (e) => {
      intervalSec = Number(e.target.value) || 3;
      api.patch("/api/settings", { sysmon_interval_sec: intervalSec }).catch(() => {});
      restartTimer();
    });
  };

  const restartTimer = () => {
    if (sysTimer) window.clearInterval(sysTimer);
    sysTimer = window.setInterval(() => {
      if (!document.getElementById("sysHost")) { window.clearInterval(sysTimer); sysTimer = null; return; }
      if (!paused) draw();
    }, intervalSec * 1000);
  };

  await draw();
  restartTimer();
}
