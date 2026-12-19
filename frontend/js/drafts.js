/**
 * Reusable debounced local draft recovery helper (DevDesk v3.6.0).
 * Temporary drafts stay strictly in browser localStorage and never overwrite
 * saved SQLite records without explicit user action.
 */

const PREFIX = "devdesk_draft:";

export function saveDraft(key, value) {
  try {
    const payload = { value, saved_at: new Date().toISOString() };
    localStorage.setItem(PREFIX + key, JSON.stringify(payload));
    return payload.saved_at;
  } catch {
    return null;
  }
}

export function loadDraft(key) {
  try {
    const raw = localStorage.getItem(PREFIX + key);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === "object" ? parsed : null;
  } catch {
    return null;
  }
}

export function clearDraft(key) {
  try {
    localStorage.removeItem(PREFIX + key);
  } catch { /* ignore */ }
}

export function clearAllRecoverySession() {
  try {
    localStorage.removeItem("devdesk_last_route");
    Object.keys(localStorage)
      .filter((k) => k.startsWith(PREFIX))
      .forEach((k) => localStorage.removeItem(k));
  } catch { /* ignore */ }
}
