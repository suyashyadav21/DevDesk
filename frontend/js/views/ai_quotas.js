/**
 * AI Usage & Quota Tracker (DevDesk v3.0) — 100% manual local tracking.
 * Never scrapes provider websites or connects to external APIs.
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { closeModal, escapeHtml, openModal, toast } from "../ui.js";

function formatCountdown(iso) {
  if (!iso) return "Not set";
  const diff = Date.parse(iso) - Date.now();
  if (Number.isNaN(diff)) return iso;
  if (diff <= 0) return "Reset due";
  const hrs = Math.floor(diff / 3600000);
  const days = Math.floor(hrs / 24);
  if (days > 0) return `${days}d ${hrs % 24}h left`;
  return `${hrs}h ${Math.floor((diff % 3600000) / 60000)}m left`;
}

export async function renderAiQuotas(root) {
  const draw = async () => {
    let data;
    try { data = await api.get("/api/quotas"); }
    catch (err) { root.innerHTML = `<div class="notice warning">${icon("alert", 15)}<span>${escapeHtml(err.message)}</span></div>`; return; }
    const quotas = data.quotas || [];

    root.innerHTML = `
      <div class="page-header">
        <div>
          <h1 class="page-title">AI Quotas</h1>
          <p class="page-subtitle">Manually tracked AI usage limits, reset countdowns &amp; snapshot history</p>
        </div>
        <div class="page-actions">
          <button class="btn btn-primary btn-sm" type="button" id="qtAddBtn">${icon("plus", 13)}Add Service</button>
        </div>
      </div>

      <div class="notice" style="margin-bottom:14px">${icon("info", 15)}<span>All values are <strong>manually entered</strong>. DevDesk never scrapes provider sites, requests credentials, or claims live quota sync.</span></div>

      ${quotas.length ? `
        <div class="projects-grid">
          ${quotas.map((q) => {
            const remPct = Math.max(0, Math.round(100 - Number(q.usage_percent || 0)));
            const cls = q.is_low ? "error" : remPct < 40 ? "warning" : "success";
            return `
              <div class="card" style="display:flex;flex-direction:column;gap:10px">
                <div style="display:flex;justify-content:space-between;align-items:flex-start">
                  <div>
                    <strong style="font-size:14px">${escapeHtml(q.service_name)}</strong>
                    <div class="muted" style="font-size:11px">${escapeHtml(q.plan_name || "Custom plan")}${q.reset_schedule ? ` · ${escapeHtml(q.reset_schedule)}` : ""}</div>
                  </div>
                  <span class="badge ${q.is_low ? "badge-error" : "badge-success"}">${remPct}% left</span>
                </div>
                <div class="progress-track"><div class="progress-fill ${cls}" style="width:${remPct}%"></div></div>
                <div style="display:flex;justify-content:space-between;font-size:11px" class="muted">
                  <span>${q.remaining_quota !== null && q.total_quota ? `${q.remaining_quota} / ${q.total_quota} ${escapeHtml(q.custom_unit || q.quota_type)}` : `${q.usage_percent}% used (manual)`}</span>
                  <span>Reset: ${escapeHtml(formatCountdown(q.reset_at))}</span>
                </div>
                ${q.avg_snapshot_delta_pct !== null || q.est_remaining_tasks !== null ? `
                  <div class="muted" style="font-size:11px;display:flex;gap:8px;flex-wrap:wrap">
                    ${q.avg_snapshot_delta_pct !== null ? `<span class="badge" title="Calculated from manual snapshot deltas">Est. ${q.avg_snapshot_delta_pct}%/snapshot</span>` : ""}
                    ${q.est_remaining_tasks !== null ? `<span class="badge badge-accent" title="Estimate only">~${q.est_remaining_tasks} task(s) left (est.)</span>` : ""}
                  </div>
                ` : ""}
                ${q.notes ? `<div class="secondary" style="font-size:12px">${escapeHtml(q.notes)}</div>` : ""}
                <div style="display:flex;justify-content:flex-end;gap:6px;margin-top:auto">
                  <button class="btn btn-sm" type="button" data-qt-upd="${q.id}">Update Usage</button>
                  <button class="fav-btn" type="button" data-qt-del="${q.id}">${icon("trash", 13)}</button>
                </div>
              </div>
            `;
          }).join("")}
        </div>
      ` : `
        <div class="empty-state">
          <div class="empty-icon">${icon("barChart", 20)}</div>
          <div class="empty-title">No AI services tracked yet</div>
          <div class="empty-desc">Add a percentage-based or exact quota entry for Antigravity, ChatGPT, Claude, or Gemini.</div>
        </div>
      `}
    `;

    root.querySelector("#qtAddBtn").addEventListener("click", () => {
      openModal({
        title: "Track AI Service Quota",
        bodyHtml: `
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
            <div class="field"><label class="field-label">Service Name</label><input id="qaName" class="input" placeholder="e.g., Google Antigravity" /></div>
            <div class="field"><label class="field-label">Subscription Plan</label><input id="qaPlan" class="input" placeholder="e.g., Pro" /></div>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px">
            <div class="field"><label class="field-label">Quota Type</label><select id="qaUnit" class="select"><option value="percent">Percentage (%)</option><option value="requests">Requests</option><option value="tokens">Tokens</option><option value="credits">Credits</option><option value="custom">Custom</option></select></div>
            <div class="field"><label class="field-label">Used Percentage (0–100)</label><input id="qaPct" class="input" type="number" min="0" max="100" step="0.1" value="0" /></div>
            <div class="field"><label class="field-label">Warn At Remaining %</label><input id="qaWarn" class="input" type="number" min="1" max="90" value="20" /></div>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
            <div class="field"><label class="field-label">Reset Schedule</label><select id="qaSched" class="select"><option value="Daily">Daily</option><option value="Weekly" selected>Weekly</option><option value="Monthly">Monthly</option><option value="Custom">Custom</option></select></div>
            <div class="field"><label class="field-label">Next Reset Date</label><input id="qaReset" class="input" type="date" /></div>
          </div>
          <div class="field"><label class="field-label">Notes</label><input id="qaNotes" class="input" placeholder="Manual tracking notes (no credentials)" /></div>
        `,
        footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="qaSave">Save</button>`,
        onMount: (m) => m.querySelector("#qaSave").addEventListener("click", async () => {
          const name = m.querySelector("#qaName").value.trim();
          if (!name) return;
          await api.post("/api/quotas", {
            service_name: name,
            plan_name: m.querySelector("#qaPlan").value.trim(),
            quota_type: m.querySelector("#qaUnit").value,
            usage_percent: Number(m.querySelector("#qaPct").value) || 0,
            warning_threshold_pct: Number(m.querySelector("#qaWarn").value) || 20,
            reset_schedule: m.querySelector("#qaSched").value,
            reset_at: m.querySelector("#qaReset").value ? `${m.querySelector("#qaReset").value}T00:00:00` : null,
            notes: m.querySelector("#qaNotes").value.trim(),
          });
          closeModal(); toast("Quota tracker added", "success"); draw();
        }),
      });
    });

    root.querySelectorAll("[data-qt-upd]").forEach((btn) => btn.addEventListener("click", () => {
      const q = quotas.find((x) => x.id === Number(btn.getAttribute("data-qt-upd")));
      if (!q) return;
      openModal({
        title: `Update ${q.service_name}`,
        bodyHtml: `
          <div class="field"><label class="field-label">Current Usage % (0–100)</label><input id="quPct" class="input" type="number" min="0" max="100" value="${q.usage_percent}" /></div>
          <div class="field"><label class="field-label">Snapshot Note</label><input id="quNote" class="input" placeholder="e.g., After v3.0 build" /></div>
        `,
        footerHtml: `<button class="btn" type="button" data-modal-close>Cancel</button><button class="btn btn-primary" type="button" id="quSave">Record Snapshot</button>`,
        onMount: (m) => m.querySelector("#quSave").addEventListener("click", async () => {
          await api.patch(`/api/quotas/${q.id}`, { usage_percent: Number(m.querySelector("#quPct").value) || 0, snapshot_note: m.querySelector("#quNote").value.trim() });
          closeModal(); toast("Usage snapshot recorded", "success"); draw();
        }),
      });
    }));

    root.querySelectorAll("[data-qt-del]").forEach((btn) => btn.addEventListener("click", async () => {
      await api.delete(`/api/quotas/${btn.getAttribute("data-qt-del")}`); draw();
    }));
  };

  draw();
}
