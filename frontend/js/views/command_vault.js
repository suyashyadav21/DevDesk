/**
 * Command Vault — searchable, copy-only command library (never executes commands).
 */

import { api } from "../api.js";
import { icon } from "../icons.js";
import { state } from "../state.js";
import { closeModal, confirmDialog, copyText, escapeHtml, openModal, toast } from "../ui.js";

const vaultFilters = { query: "", category: "", favOnly: false };

function openCommandModal(existing, onSaved) {
  const isEdit = Boolean(existing);
  const cats = Array.from(new Set(["Git", "Python", "Flutter", "Rust", "General", ...state.commands.map((c) => c.category)]));
  openModal({
    title: isEdit ? "Edit Command" : "New Command",
    bodyHtml: `
      <div class="field">
        <label class="field-label" for="cmdName">Name</label>
        <input id="cmdName" class="input" value="${escapeHtml(existing?.name || "")}" placeholder="e.g., Run local server" required />
      </div>
      <div class="field">
        <label class="field-label" for="cmdText">Command (copy-only)</label>
        <textarea id="cmdText" class="textarea mono" style="min-height:80px;font-size:12px" placeholder="git status -sb" required>${escapeHtml(existing?.command || "")}</textarea>
      </div>
      <div class="field">
        <label class="field-label" for="cmdDesc">Description</label>
        <input id="cmdDesc" class="input" value="${escapeHtml(existing?.description || "")}" placeholder="Short note about what this command does" />
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
        <div class="field">
          <label class="field-label" for="cmdCat">Category</label>
          <input id="cmdCat" class="input" list="cmdCatList" value="${escapeHtml(existing?.category || "General")}" />
          <datalist id="cmdCatList">${cats.map((c) => `<option value="${escapeHtml(c)}"></option>`).join("")}</datalist>
        </div>
        <div class="field">
          <label class="field-label" for="cmdProj">Associated Project</label>
          <select id="cmdProj" class="select">
            <option value="">None (Global)</option>
            ${state.projects.map((p) => `<option value="${p.id}" ${Number(existing?.project_id) === p.id ? "selected" : ""}>${escapeHtml(p.name)}</option>`).join("")}
          </select>
        </div>
      </div>
      <label class="check-label">
        <input id="cmdFav" type="checkbox" ${existing?.favorite ? "checked" : ""} />
        Mark as favorite
      </label>
    `,
    footerHtml: `
      <button class="btn" type="button" data-modal-close>Cancel</button>
      <button class="btn btn-primary" type="button" id="cmdSaveBtn">${isEdit ? "Save Changes" : "Create Command"}</button>
    `,
    onMount: (modal) => {
      modal.querySelector("#cmdSaveBtn").addEventListener("click", async () => {
        const payload = {
          name: modal.querySelector("#cmdName").value.trim(),
          command: modal.querySelector("#cmdText").value.trim(),
          description: modal.querySelector("#cmdDesc").value.trim(),
          category: modal.querySelector("#cmdCat").value.trim() || "General",
          project_id: modal.querySelector("#cmdProj").value || null,
          favorite: modal.querySelector("#cmdFav").checked,
        };
        if (!payload.name || !payload.command) {
          toast("Name and command text are required.", "warning");
          return;
        }
        try {
          if (isEdit) {
            const res = await api.patch(`/api/commands/${existing.id}`, payload);
            state.commands = state.commands.map((c) => (c.id === existing.id ? res.command : c));
            toast("Command updated", "success");
          } else {
            const res = await api.post("/api/commands", payload);
            state.commands.unshift(res.command);
            toast("Command added to vault", "success");
          }
          closeModal();
          onSaved();
        } catch (err) {
          toast(err.message, "error");
        }
      });
    },
  });
}

export async function renderCommandVault(root, hooks) {
  const categories = Array.from(new Set(state.commands.map((c) => c.category))).sort();

  const renderGrid = () => {
    const q = vaultFilters.query.trim().toLowerCase();
    const items = state.commands.filter((c) => {
      if (vaultFilters.favOnly && !c.favorite) return false;
      if (vaultFilters.category && c.category !== vaultFilters.category) return false;
      if (q) {
        return (
          c.name.toLowerCase().includes(q) ||
          c.command.toLowerCase().includes(q) ||
          (c.description || "").toLowerCase().includes(q) ||
          (c.category || "").toLowerCase().includes(q)
        );
      }
      return true;
    });

    const wrap = root.querySelector("#vaultGridWrap");
    if (!items.length) {
      wrap.innerHTML = `<div class="empty-state"><div class="empty-icon">${icon("terminal", 20)}</div><div class="empty-title">No commands found</div><div class="empty-desc">Try a different filter or create a new saved command.</div></div>`;
      return;
    }

    wrap.innerHTML = `
      <div class="commands-grid">
        ${items.map((c) => `
          <article class="command-card">
            <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:8px">
              <div style="min-width:0">
                <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
                  <strong style="font-size:13.5px">${escapeHtml(c.name)}</strong>
                  <span class="badge">${escapeHtml(c.category)}</span>
                  ${c.is_example ? `<span class="badge badge-accent">Example</span>` : ""}
                  ${c.project_name ? `<span class="badge">${escapeHtml(c.project_name)}</span>` : ""}
                </div>
                ${c.description ? `<div class="muted" style="font-size:12px;margin-top:3px">${escapeHtml(c.description)}</div>` : ""}
              </div>
              <div style="display:flex;align-items:center;gap:2px">
                <button class="fav-btn ${c.favorite ? "active" : ""}" type="button" data-fav="${c.id}" title="Favorite">${icon(c.favorite ? "starFill" : "star", 14)}</button>
                <button class="fav-btn" type="button" data-edit="${c.id}" title="Edit">${icon("edit", 13)}</button>
                <button class="fav-btn" type="button" data-del="${c.id}" title="Delete">${icon("trash", 13)}</button>
              </div>
            </div>
            <div class="code-block">${escapeHtml(c.command)}</div>
            <div style="display:flex;justify-content:flex-end">
              <button class="btn btn-sm" type="button" data-copy="${c.id}">${icon("copy", 12)}Copy command</button>
            </div>
          </article>
        `).join("")}
      </div>
    `;

    wrap.querySelectorAll("[data-copy]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const c = state.commands.find((x) => x.id === Number(btn.getAttribute("data-copy")));
        if (c) copyText(c.command, `Copied: ${c.name}`);
      });
    });
    wrap.querySelectorAll("[data-fav]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const c = state.commands.find((x) => x.id === Number(btn.getAttribute("data-fav")));
        if (!c) return;
        const res = await api.patch(`/api/commands/${c.id}`, { favorite: !c.favorite });
        Object.assign(c, res.command);
        renderGrid();
      });
    });
    wrap.querySelectorAll("[data-edit]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const c = state.commands.find((x) => x.id === Number(btn.getAttribute("data-edit")));
        if (c) openCommandModal(c, () => renderCommandVault(root, hooks));
      });
    });
    wrap.querySelectorAll("[data-del]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const c = state.commands.find((x) => x.id === Number(btn.getAttribute("data-del")));
        if (!c) return;
        const ok = await confirmDialog({
          title: `Delete "${c.name}"?`,
          message: "This command will be permanently removed from your local vault.",
          confirmLabel: "Delete",
          danger: true,
        });
        if (!ok) return;
        await api.delete(`/api/commands/${c.id}`);
        state.commands = state.commands.filter((x) => x.id !== c.id);
        hooks.updateSidebarBadges?.();
        renderGrid();
        toast("Command deleted", "info");
      });
    });
  };

  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Command Vault</h1>
        <p class="page-subtitle">Curated copy-only snippets — DevDesk never executes commands from the browser</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-primary" type="button" id="vaultNewBtn">${icon("plus", 14)}New Command</button>
      </div>
    </div>

    <div class="toolbar">
      <div class="toolbar-group" style="flex:1">
        <div class="search-wrap" style="flex:1;max-width:340px">
          ${icon("search", 14)}
          <input id="vaultSearch" class="input" type="search" placeholder="Search commands…" value="${escapeHtml(vaultFilters.query)}" />
        </div>
        <select id="vaultCat" class="select" style="width:auto;min-width:140px">
          <option value="">All categories</option>
          ${categories.map((cat) => `<option value="${escapeHtml(cat)}" ${vaultFilters.category === cat ? "selected" : ""}>${escapeHtml(cat)}</option>`).join("")}
        </select>
        <label class="check-label">
          <input id="vaultFavOnly" type="checkbox" ${vaultFilters.favOnly ? "checked" : ""} />
          Favorites only
        </label>
      </div>
    </div>

    <div id="vaultGridWrap"></div>
  `;

  root.querySelector("#vaultNewBtn").addEventListener("click", () => {
    openCommandModal(null, () => {
      hooks.updateSidebarBadges?.();
      renderCommandVault(root, hooks);
    });
  });
  root.querySelector("#vaultSearch").addEventListener("input", (e) => {
    vaultFilters.query = e.target.value;
    renderGrid();
  });
  root.querySelector("#vaultCat").addEventListener("change", (e) => {
    vaultFilters.category = e.target.value;
    renderGrid();
  });
  root.querySelector("#vaultFavOnly").addEventListener("change", (e) => {
    vaultFilters.favOnly = e.target.checked;
    renderGrid();
  });

  renderGrid();
}
