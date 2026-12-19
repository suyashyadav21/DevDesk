# DevDesk v4.0.0 — Security & Reliability Audit

**Date:** 2026-12-20  
**Baseline:** DevDesk v3.9.0 (`main`, schema v5)
**Pre-v4.0 Backup:** `data/backups/devdesk-pre-v40-milestone-20261219T223247Z.db` (`221,184` bytes, `integrity_check: ok`)

## v4.0.0 Fixes

| ID | Severity | Component | Finding | Fix Implemented | Regression Test |
|---|---|---|---|---|---|
| F-16 | **High (UI/XSS)** | `code_explorer.js`, `snippets.js` | Sequential regex syntax highlighting re-parsed generated HTML `<span>` attributes, corrupting JS imports (`var(--success)">`). | Replaced with single-pass `highlightCodeTokens()` in `frontend/js/ui.js` scanning raw source text once and escaping every token. | `test_syntax_highlighter_single_pass_no_html_corruption` |
| F-17 | **Medium** | `frontend/index.html`, `app.js` | Sidebar displayed stale hardcoded `3.2` badge while About/Diagnostics displayed canonical version. | Replaced with dynamic `#sidebarVersionPill` bound to `state.app.version`. | `test_sidebar_version_is_dynamic_and_not_hardcoded` |
| F-18 | **Medium** | `backend/server.py` | Legacy `DevDesk` project record retained empty `languages_json` in SQLite while Intelligence/Studio scanned live on disk. | Added `backfill_missing_stacks()` populating only empty `languages` records via `detect_stack()`. | `test_backfill_missing_stacks_populates_empty_languages_only` |
| F-19 | **Low** | `frontend/js/ui.js`, `portfolio.js` | `renderSafeMarkdown()` joined block HTML with `\n` inside `white-space:pre-wrap` preview containers, causing double/triple vertical spacing. | Joined block HTML with `""`, used semantic `<p>`/`<ul>`/`<li>`, and set `white-space:normal` on `#psPreview`. | `test_markdown_preview_compact_no_newline_double_spacing` |

## Residual Risks
- Remote GitHub Actions CI (`.github/workflows/ci.yml`) has not been executed remotely yet (no push performed).
- Genuine product screenshots for `docs/screenshots/` and final v4.0.0 visual spot-check require user browser verification.
- Heuristic credential detection cannot guarantee detection of every secret format.
