/**
 * Safe DOM helpers, formatters, toasts, modals, and contextual menus.
 */

import { icon } from "./icons.js";

export function escapeHtml(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function formatRelativeTime(iso) {
  if (!iso) return "—";
  const ts = Date.parse(iso);
  if (Number.isNaN(ts)) return iso;
  const diffSec = Math.round((Date.now() - ts) / 1000);
  if (diffSec < 60) return "just now";
  const diffMin = Math.round(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.round(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  const diffDay = Math.round(diffHr / 24);
  if (diffDay < 30) return `${diffDay}d ago`;
  return new Date(ts).toLocaleDateString();
}

export function formatShortDate(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

export async function copyText(text, label = "Copied to clipboard") {
  try {
    await navigator.clipboard.writeText(text);
    toast(label, "success");
    return true;
  } catch {
    try {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
      toast(label, "success");
      return true;
    } catch {
      toast("Could not copy to clipboard", "error");
      return false;
    }
  }
}

export function toast(message, type = "info", durationMs = 2800) {
  const root = document.getElementById("toastRoot");
  if (!root) return;
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  const ic = type === "success" ? "check" : type === "error" ? "alert" : type === "warning" ? "alert" : "info";
  el.innerHTML = `${icon(ic, 15)}<span>${escapeHtml(message)}</span>`;
  root.appendChild(el);
  window.setTimeout(() => {
    el.style.opacity = "0";
    el.style.transform = "translateY(6px)";
    el.style.transition = "opacity 160ms ease, transform 160ms ease";
    window.setTimeout(() => el.remove(), 180);
  }, durationMs);
}

let activeModalClose = null;

export function closeModal() {
  const root = document.getElementById("modalRoot");
  if (root) root.innerHTML = "";
  if (activeModalClose) {
    document.removeEventListener("keydown", activeModalClose);
    activeModalClose = null;
  }
}

export function openModal({ title, bodyHtml, footerHtml, onMount }) {
  closeModal();
  const root = document.getElementById("modalRoot");
  if (!root) return;
  root.innerHTML = `
    <div class="modal-backdrop" role="dialog" aria-modal="true" aria-label="${escapeHtml(title)}">
      <div class="modal-panel">
        <div class="modal-header">
          <h2 class="modal-title">${escapeHtml(title)}</h2>
          <button class="btn btn-ghost btn-icon sm" data-modal-close type="button" aria-label="Close modal">${icon("x", 15)}</button>
        </div>
        <div class="modal-body">${bodyHtml}</div>
        ${footerHtml ? `<div class="modal-footer">${footerHtml}</div>` : ""}
      </div>
    </div>
  `;
  const backdrop = root.querySelector(".modal-backdrop");
  backdrop.addEventListener("click", (e) => {
    if (e.target === backdrop) closeModal();
  });
  root.querySelectorAll("[data-modal-close]").forEach((btn) => {
    btn.addEventListener("click", closeModal);
  });
  activeModalClose = (e) => {
    if (e.key === "Escape") closeModal();
  };
  document.addEventListener("keydown", activeModalClose);
  if (typeof onMount === "function") onMount(root);
  const firstInput = root.querySelector("input, textarea, select");
  if (firstInput) firstInput.focus();
}

export function confirmDialog({ title, message, confirmLabel = "Confirm", danger = false }) {
  return new Promise((resolve) => {
    openModal({
      title,
      bodyHtml: `<p class="secondary" style="margin:0;line-height:1.6">${escapeHtml(message)}</p>`,
      footerHtml: `
        <button class="btn" type="button" data-modal-cancel>Cancel</button>
        <button class="btn ${danger ? "btn-danger" : "btn-primary"}" type="button" data-modal-ok>${escapeHtml(confirmLabel)}</button>
      `,
      onMount: (root) => {
        root.querySelector("[data-modal-cancel]").addEventListener("click", () => {
          closeModal();
          resolve(false);
        });
        root.querySelector("[data-modal-ok]").addEventListener("click", () => {
          closeModal();
          resolve(true);
        });
      },
    });
  });
}

let activeCtxDismiss = null;

export function closeContextMenu() {
  const root = document.getElementById("contextMenuRoot");
  if (root) root.innerHTML = "";
  if (activeCtxDismiss) {
    document.removeEventListener("click", activeCtxDismiss, true);
    document.removeEventListener("keydown", activeCtxDismiss);
    activeCtxDismiss = null;
  }
}

export function openContextMenu(anchorEl, items) {
  closeContextMenu();
  const root = document.getElementById("contextMenuRoot");
  if (!root) return;
  const menu = document.createElement("div");
  menu.className = "context-menu";
  menu.setAttribute("role", "menu");
  menu.innerHTML = items
    .map((item, i) => {
      if (item.sep) return `<div class="ctx-sep"></div>`;
      return `<button type="button" class="ctx-item ${item.danger ? "danger" : ""}" data-idx="${i}" role="menuitem">${icon(item.icon || "arrowRight", 14)}<span>${escapeHtml(item.label)}</span></button>`;
    })
    .join("");
  root.appendChild(menu);

  const rect = anchorEl.getBoundingClientRect();
  const menuRect = menu.getBoundingClientRect();
  let left = rect.right - menuRect.width;
  if (left < 8) left = rect.left;
  if (left + menuRect.width > window.innerWidth - 8) left = window.innerWidth - menuRect.width - 8;
  let top = rect.bottom + 6;
  if (top + menuRect.height > window.innerHeight - 8) top = rect.top - menuRect.height - 6;
  menu.style.left = `${Math.max(8, left)}px`;
  menu.style.top = `${Math.max(8, top)}px`;

  menu.querySelectorAll("[data-idx]").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const idx = Number(btn.getAttribute("data-idx"));
      closeContextMenu();
      items[idx]?.onSelect?.();
    });
  });

  activeCtxDismiss = (e) => {
    if (e.type === "keydown" && e.key === "Escape") {
      closeContextMenu();
    } else if (e.type === "click" && !menu.contains(e.target)) {
      closeContextMenu();
    }
  };
  window.setTimeout(() => {
    document.addEventListener("click", activeCtxDismiss, true);
    document.addEventListener("keydown", activeCtxDismiss);
  }, 0);
}

export function highlightMatch(text, query) {
  const safe = escapeHtml(text);
  const q = (query || "").trim();
  if (!q) return safe;
  const escapedQ = q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  try {
    return safe.replace(new RegExp(`(${escapedQ})`, "gi"), `<mark class="hl">$1</mark>`);
  } catch {
    return safe;
  }
}

export function setWorkspaceStatus(mode, label) {
  const dot = document.getElementById("statusDot");
  const text = document.getElementById("statusText");
  if (dot) {
    dot.classList.remove("syncing", "offline");
    if (mode === "syncing") dot.classList.add("syncing");
    if (mode === "offline") dot.classList.add("offline");
  }
  if (text && label) text.textContent = label;
}

export function formatBytes(bytes) {
  const b = Number(bytes || 0);
  if (b <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const idx = Math.min(units.length - 1, Math.floor(Math.log(b) / Math.log(1024)));
  const val = b / Math.pow(1024, idx);
  return `${val >= 10 || idx === 0 ? val.toFixed(0) : val.toFixed(1)} ${units[idx]}`;
}

export function formatDuration(seconds) {
  const s = Math.max(0, Math.floor(Number(seconds || 0)));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const rem = s % 60;
  if (h > 0) return `${h}h ${String(m).padStart(2, "0")}m ${String(rem).padStart(2, "0")}s`;
  return `${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

export function formatCompactDuration(seconds) {
  const s = Math.max(0, Math.floor(Number(seconds || 0)));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  if (h > 0) return `${h}h ${m}m`;
  if (m > 0) return `${m}m`;
  return `${s}s`;
}

/**
 * Safe minimal Markdown renderer — HTML-escapes EVERYTHING first to prevent XSS.
 */
export function renderSafeMarkdown(md) {
  if (!md) return "";
  const lines = escapeHtml(md).split("\n");
  const out = [];
  let inCode = false;
  for (const line of lines) {
    if (line.startsWith("```")) {
      out.push(inCode ? "</pre>" : '<pre class="code-block" style="margin:6px 0">');
      inCode = !inCode;
      continue;
    }
    if (inCode) {
      out.push(line);
      continue;
    }
    let html = line
      .replace(/`([^`]+)`/g, '<code style="background:var(--elevated);padding:1px 4px;border-radius:3px;font-size:12px">$1</code>')
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/\*([^*]+)\*/g, "<em>$1</em>");
    if (line.startsWith("### ")) out.push(`<h4 style="margin:10px 0 4px;font-size:13px">${html.slice(4)}</h4>`);
    else if (line.startsWith("## ")) out.push(`<h3 style="margin:12px 0 4px;font-size:14px">${html.slice(3)}</h3>`);
    else if (line.startsWith("# ")) out.push(`<h2 style="margin:12px 0 6px;font-size:16px">${html.slice(2)}</h2>`);
    else if (line.startsWith("- ")) out.push(`<div style="padding-left:12px">• ${html.slice(2)}</div>`);
    else if (line.trim() === "") out.push(`<div style="height:6px"></div>`);
    else out.push(`<div>${html}</div>`);
  }
  if (inCode) out.push("</pre>");
  return out.join("\n");
}
