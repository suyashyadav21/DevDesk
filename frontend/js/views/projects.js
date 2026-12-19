/**
 * Projects discovery, search, filter, sort, card/list toggle & quick actions view.
 */

import { api } from "../api.js";
import { icon, langColor } from "../icons.js";
import { deterministicColor, navigate, state } from "../state.js";
import {
  confirmDialog,
  copyText,
  escapeHtml,
  formatRelativeTime,
  openContextMenu,
  toast,
} from "../ui.js";

const filters = {
  query: "",
  language: "",
  status: "all",
  sort: "default",
};

function getFilteredProjects() {
  let list = [...state.projects];
  const q = filters.query.trim().toLowerCase();
  if (q) {
    list = list.filter(
      (p) =>
        p.name.toLowerCase().includes(q) ||
        p.path.toLowerCase().includes(q) ||
        (p.languages || []).some((l) => l.toLowerCase().includes(q)) ||
        (p.frameworks || []).some((f) => f.toLowerCase().includes(q)) ||
        (p.git?.branch || "").toLowerCase().includes(q)
    );
  }
  if (filters.language) {
    list = list.filter((p) => (p.languages || []).includes(filters.language));
  }
  if (filters.status === "favorites") {
    list = list.filter((p) => p.is_favorite);
  } else if (filters.status === "attention") {
    list = list.filter((p) => p.git?.needs_attention);
  } else if (filters.status === "clean") {
    list = list.filter((p) => p.git?.is_git && !p.git?.needs_attention);
  } else if (filters.status === "missing") {
    list = list.filter((p) => !p.exists);
  }

  if (filters.sort === "name") {
    list.sort((a, b) => a.name.localeCompare(b.name));
  } else if (filters.sort === "recent") {
    list.sort((a, b) => (b.last_opened_at || "").localeCompare(a.last_opened_at || ""));
  } else if (filters.sort === "tasks") {
    list.sort((a, b) => (b.pending_tasks || 0) - (a.pending_tasks || 0));
  } else {
    list.sort(
      (a, b) =>
        Number(b.is_pinned) - Number(a.is_pinned) ||
        Number(b.is_favorite) - Number(a.is_favorite) ||
        a.name.localeCompare(b.name)
    );
  }
  return list;
}

async function runProjectAction(project, action) {
  try {
    await api.post(`/api/projects/${project.id}/action`, { action });
    toast(
      action === "explorer" ? `Opened ${project.name} in File Explorer` : `Opened PowerShell in ${project.name}`,
      "success"
    );
  } catch (err) {
    toast(err.message, "error");
  }
}

export async function renderProjects(root, hooks) {
  const allLangs = Array.from(
    new Set(state.projects.flatMap((p) => p.languages || []))
  ).sort();

  const renderContent = () => {
    const items = getFilteredProjects();
    const listWrap = root.querySelector("#projectsListWrap");
    if (!listWrap) return;

    if (!items.length) {
      listWrap.innerHTML = `
        <div class="empty-state">
          <div class="empty-icon">${icon("projects", 20)}</div>
          <div class="empty-title">${state.projects.length ? "No matching projects" : "No projects registered yet"}</div>
          <div class="empty-desc">
            ${state.projects.length
              ? "Try adjusting your search or filter criteria."
              : `Scan ${escapeHtml(state.settings.discovery_dir)} to discover Git repositories automatically.`}
          </div>
          <div style="display:flex;gap:8px;margin-top:4px">
            <button class="btn btn-primary btn-sm" type="button" id="emptyScanBtn">${icon("search", 13)}Discover</button>
            <button class="btn btn-sm" type="button" id="emptyAddBtn">${icon("plus", 13)}Add manually</button>
          </div>
        </div>
      `;
      listWrap.querySelector("#emptyScanBtn")?.addEventListener("click", () => hooks.discoverProjects?.());
      listWrap.querySelector("#emptyAddBtn")?.addEventListener("click", () => hooks.openAddProjectModal?.());
      return;
    }

    if (state.projectViewMode === "list") {
      listWrap.innerHTML = `
        <table class="projects-table">
          <thead>
            <tr>
              <th>Project</th>
              <th>Stack</th>
              <th>Branch</th>
              <th>Status</th>
              <th>Tasks</th>
              <th style="text-align:right">Actions</th>
            </tr>
          </thead>
          <tbody>
            ${items.map((p) => {
              const git = p.git || {};
              const statusBadge = !p.exists
                ? `<span class="badge badge-error">Missing</span>`
                : git.is_git
                  ? git.needs_attention
                    ? `<span class="badge badge-warning">Attention</span>`
                    : `<span class="badge badge-success">Clean</span>`
                  : `<span class="badge">Local</span>`;
              return `
                <tr data-pid="${p.id}">
                  <td>
                    <div style="display:flex;align-items:center;gap:6px;font-weight:500">
                      ${p.is_pinned ? icon("pin", 12, "muted") : ""}
                      <span>${escapeHtml(p.name)}</span>
                    </div>
                    <div class="mono muted" style="font-size:11px;max-width:260px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${escapeHtml(p.path)}</div>
                  </td>
                  <td>
                    <div class="project-tags">
                      ${(p.languages || []).slice(0, 2).map((l) => `<span class="badge"><span class="lang-dot" style="background:${langColor(l)}"></span>${escapeHtml(l)}</span>`).join("")}
                    </div>
                  </td>
                  <td class="mono" style="font-size:12px">${git.is_git ? escapeHtml(git.branch || "HEAD") : "—"}</td>
                  <td>${statusBadge}</td>
                  <td>${p.pending_tasks || 0}</td>
                  <td style="text-align:right;white-space:nowrap">
                    <button class="fav-btn ${p.is_favorite ? "active" : ""}" type="button" data-fav="${p.id}" title="Toggle favorite">${icon(p.is_favorite ? "starFill" : "star", 14)}</button>
                    <button class="fav-btn" type="button" data-menu="${p.id}" title="More actions">${icon("more", 15)}</button>
                  </td>
                </tr>
              `;
            }).join("")}
          </tbody>
        </table>
      `;
    } else {
      listWrap.innerHTML = `
        <div class="projects-grid">
          ${items.map((p) => {
            const git = p.git || {};
            const statusBadge = !p.exists
              ? `<span class="badge badge-error">Missing</span>`
              : git.is_git
                ? git.needs_attention
                  ? `<span class="badge badge-warning">Attention</span>`
                  : `<span class="badge badge-success">Clean</span>`
                : `<span class="badge">Local</span>`;
            return `
              <article class="project-card" data-pid="${p.id}" tabindex="0" role="button" aria-label="Open ${escapeHtml(p.name)}" style="border-top:2px solid ${p.color || deterministicColor(p.name)}">
                <div class="project-card-head">
                  <span class="proj-avatar" style="background:${p.color || deterministicColor(p.name)}">${escapeHtml(p.name.slice(0, 1).toUpperCase())}</span>
                  <div style="min-width:0;flex:1">
                    <h3 class="project-name">
                      ${p.is_pinned ? icon("pin", 12, "muted") : ""}
                      <span class="truncate">${escapeHtml(p.name)}</span>
                    </h3>
                    <div class="project-path" title="${escapeHtml(p.path)}">${escapeHtml(p.path)}</div>
                  </div>
                  <div style="display:flex;align-items:center;gap:2px">
                    <button class="fav-btn ${p.is_favorite ? "active" : ""}" type="button" data-fav="${p.id}" title="Favorite" aria-label="Toggle favorite">${icon(p.is_favorite ? "starFill" : "star", 14)}</button>
                    <button class="fav-btn" type="button" data-menu="${p.id}" title="Quick actions" aria-label="Project actions">${icon("more", 15)}</button>
                  </div>
                </div>

                ${p.description ? `<div class="secondary truncate" style="font-size:12px">${escapeHtml(p.description)}</div>` : ""}

                <div class="project-tags">
                  ${statusBadge}
                  <span class="badge" style="text-transform:capitalize">${escapeHtml((p.status || "active").replace("_", " "))}</span>
                  ${git.is_git ? `<span class="badge mono">${icon("branch", 11)}${escapeHtml(git.branch || "HEAD")}</span>` : ""}
                  ${(p.languages || []).slice(0, 3).map((l) => `<span class="badge"><span class="lang-dot" style="background:${langColor(l)}"></span>${escapeHtml(l)}</span>`).join("")}
                  ${(p.frameworks || []).slice(0, 1).map((f) => `<span class="badge badge-accent">${escapeHtml(f)}</span>`).join("")}
                </div>

                <div class="project-commit" title="${escapeHtml(git.latest_commit?.subject || "")}">
                  ${git.latest_commit
                    ? `${escapeHtml(git.latest_commit.subject)}`
                    : git.error
                      ? `<span class="muted">${escapeHtml(git.error)}</span>`
                      : `<span class="muted">No commits recorded</span>`}
                </div>

                <div class="project-card-foot">
                  <span>${p.pending_tasks || 0} task${p.pending_tasks === 1 ? "" : "s"}${p.milestone_count ? ` · ${p.milestone_count} ms` : ""}${git.latest_commit ? ` · ${escapeHtml(formatRelativeTime(git.latest_commit.date))}` : ""}</span>
                  <div style="display:flex;gap:2px">
                    <button class="fav-btn" style="width:24px;height:24px" type="button" data-qact="explorer" data-qpid="${p.id}" title="Open in File Explorer" ${!p.exists ? "disabled" : ""}>${icon("folderOpen", 13)}</button>
                    <button class="fav-btn" style="width:24px;height:24px" type="button" data-qact="powershell" data-qpid="${p.id}" title="Open PowerShell" ${!p.exists ? "disabled" : ""}>${icon("terminal", 13)}</button>
                    <button class="fav-btn" style="width:24px;height:24px" type="button" data-qact="handoff" data-qpid="${p.id}" title="AI Handoff">${icon("sparkles", 13)}</button>
                  </div>
                </div>
              </article>
            `;
          }).join("")}
        </div>
      `;
    }

    listWrap.querySelectorAll("[data-qact]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const pid = Number(btn.getAttribute("data-qpid"));
        const p = state.projects.find((x) => x.id === pid);
        if (!p) return;
        const act = btn.getAttribute("data-qact");
        if (act === "handoff") navigate(`/ai-handoff/${p.id}`);
        else runProjectAction(p, act);
      });
    });

    listWrap.querySelectorAll("[data-pid]").forEach((el) => {
      el.addEventListener("click", (e) => {
        if (e.target.closest("[data-fav]") || e.target.closest("[data-menu]") || e.target.closest("[data-qact]")) return;
        navigate(`/project/${el.getAttribute("data-pid")}`);
      });
      el.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          navigate(`/project/${el.getAttribute("data-pid")}`);
        }
      });
    });

    listWrap.querySelectorAll("[data-fav]").forEach((btn) => {
      btn.addEventListener("click", async (e) => {
        e.stopPropagation();
        const pid = Number(btn.getAttribute("data-fav"));
        const p = state.projects.find((x) => x.id === pid);
        if (!p) return;
        try {
          const res = await api.patch(`/api/projects/${pid}`, { is_favorite: !p.is_favorite });
          Object.assign(p, res.project);
          renderContent();
        } catch (err) {
          toast(err.message, "error");
        }
      });
    });

    listWrap.querySelectorAll("[data-menu]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const pid = Number(btn.getAttribute("data-menu"));
        const p = state.projects.find((x) => x.id === pid);
        if (!p) return;
        openContextMenu(btn, [
          { label: "Open Details", icon: "arrowRight", onSelect: () => navigate(`/project/${p.id}`) },
          { label: "Generate AI Context", icon: "sparkles", onSelect: () => navigate(`/ai-context/${p.id}`) },
          { sep: true },
          { label: "Open in File Explorer", icon: "folderOpen", onSelect: () => runProjectAction(p, "explorer") },
          { label: "Open PowerShell Here", icon: "terminal", onSelect: () => runProjectAction(p, "powershell") },
          { label: "Copy Project Path", icon: "copy", onSelect: () => copyText(p.path, "Path copied") },
          ...(p.git?.remote_url
            ? [{ label: "Copy Repository URL", icon: "copy", onSelect: () => copyText(p.git.remote_url, "Remote URL copied") }]
            : []),
          { sep: true },
          {
            label: p.is_pinned ? "Unpin Project" : "Pin Project",
            icon: "pin",
            onSelect: async () => {
              const res = await api.patch(`/api/projects/${p.id}`, { is_pinned: !p.is_pinned });
              Object.assign(p, res.project);
              renderContent();
            },
          },
          {
            label: "Remove from DevDesk",
            icon: "trash",
            danger: true,
            onSelect: async () => {
              const ok = await confirmDialog({
                title: `Remove "${p.name}"?`,
                message: "This only removes the entry from DevDesk. Your project files on disk will NOT be touched.",
                confirmLabel: "Remove",
                danger: true,
              });
              if (!ok) return;
              await api.delete(`/api/projects/${p.id}`);
              state.projects = state.projects.filter((x) => x.id !== p.id);
              hooks.updateSidebarBadges?.();
              renderContent();
              toast(`Removed ${p.name} from DevDesk`, "info");
            },
          },
        ]);
      });
    });
  };

  root.innerHTML = `
    <div class="page-header">
      <div>
        <h1 class="page-title">Projects</h1>
        <p class="page-subtitle">Discover and manage repositories in <span class="mono">${escapeHtml(state.settings.discovery_dir)}</span></p>
      </div>
      <div class="page-actions">
        <button class="btn" type="button" id="projRescanStacksBtn" title="Re-detect languages and frameworks">${icon("refresh", 14)}Rescan Stacks</button>
        <button class="btn" type="button" id="projDiscoverBtn">${icon("search", 14)}Discover</button>
        <button class="btn btn-primary" type="button" id="projAddBtn">${icon("plus", 14)}Add Project</button>
      </div>
    </div>

    <div class="toolbar">
      <div class="toolbar-group" style="flex:1;min-width:220px">
        <div class="search-wrap" style="flex:1;max-width:340px">
          ${icon("search", 14)}
          <input id="projSearch" class="input" type="search" placeholder="Search name, branch, stack, path…" value="${escapeHtml(filters.query)}" />
        </div>
        <select id="projLangFilter" class="select" style="width:auto;min-width:130px">
          <option value="">All languages</option>
          ${allLangs.map((l) => `<option value="${escapeHtml(l)}" ${filters.language === l ? "selected" : ""}>${escapeHtml(l)}</option>`).join("")}
        </select>
        <select id="projStatusFilter" class="select" style="width:auto;min-width:130px">
          <option value="all" ${filters.status === "all" ? "selected" : ""}>All status</option>
          <option value="favorites" ${filters.status === "favorites" ? "selected" : ""}>Favorites</option>
          <option value="attention" ${filters.status === "attention" ? "selected" : ""}>Needs attention</option>
          <option value="clean" ${filters.status === "clean" ? "selected" : ""}>Clean Git</option>
          <option value="missing" ${filters.status === "missing" ? "selected" : ""}>Missing dir</option>
        </select>
      </div>
      <div class="toolbar-group">
        <select id="projSort" class="select" style="width:auto;min-width:135px">
          <option value="default" ${filters.sort === "default" ? "selected" : ""}>Sort: Pinned</option>
          <option value="name" ${filters.sort === "name" ? "selected" : ""}>Sort: Name</option>
          <option value="recent" ${filters.sort === "recent" ? "selected" : ""}>Sort: Recent</option>
          <option value="tasks" ${filters.sort === "tasks" ? "selected" : ""}>Sort: Tasks</option>
        </select>
        <div class="segmented" role="group" aria-label="View mode">
          <button class="seg-btn ${state.projectViewMode === "grid" ? "active" : ""}" type="button" data-view="grid" title="Card view">${icon("grid", 13)}</button>
          <button class="seg-btn ${state.projectViewMode === "list" ? "active" : ""}" type="button" data-view="list" title="Compact list view">${icon("list", 13)}</button>
        </div>
      </div>
    </div>

    <div id="projectsListWrap"></div>
  `;

  root.querySelector("#projRescanStacksBtn").addEventListener("click", async () => {
    try {
      const res = await api.post("/api/projects/rescan-stacks", {});
      state.projects = res.projects || state.projects;
      toast(`Rescanned stacks for ${res.updated} project(s)`, "success");
      renderProjects(root, hooks);
    } catch (err) {
      toast(err.message, "error");
    }
  });
  root.querySelector("#projDiscoverBtn").addEventListener("click", () => hooks.discoverProjects?.());
  root.querySelector("#projAddBtn").addEventListener("click", () => hooks.openAddProjectModal?.());

  root.querySelector("#projSearch").addEventListener("input", (e) => {
    filters.query = e.target.value;
    renderContent();
  });
  root.querySelector("#projLangFilter").addEventListener("change", (e) => {
    filters.language = e.target.value;
    renderContent();
  });
  root.querySelector("#projStatusFilter").addEventListener("change", (e) => {
    filters.status = e.target.value;
    renderContent();
  });
  root.querySelector("#projSort").addEventListener("change", (e) => {
    filters.sort = e.target.value;
    renderContent();
  });
  root.querySelectorAll("[data-view]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.projectViewMode = btn.getAttribute("data-view");
      localStorage.setItem("devdesk_project_view", state.projectViewMode);
      root.querySelectorAll("[data-view]").forEach((b) => b.classList.toggle("active", b === btn));
      renderContent();
    });
  });

  renderContent();
}
