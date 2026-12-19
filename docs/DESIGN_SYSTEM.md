# DevDesk Design System

Centralized CSS custom properties live in `frontend/styles/tokens.css`.

## Themes
- **Dark (Obsidian default)**: `--bg: #09090B`, `--sidebar: #101014`, `--surface: #121217`, `--elevated: #1C1C24`, `--border: #27272F`.
- **OLED Black**: `--bg: #000000`, `--sidebar: #050507`, `--surface: #0A0A0E`.
- **Warm Light**: `--bg: #F6F5F2`, `--sidebar: #EFEEEA`, `--surface: #FFFFFF`.
- **System**: Follows `prefers-color-scheme`.

## Accents
Indigo (`#818CF8`), Violet, Ocean blue, Emerald, Rose, Amber, Monochrome, and Custom Hex. Foreground contrast (`--accent-fg`) is computed dynamically from relative luminance.

## Typography & Spacing
- Sans: `Inter`, `Segoe UI Variable`, `Segoe UI`, system-ui.
- Mono: `Cascadia Code`, `JetBrains Mono`, `Fira Code`, `Consolas`, monospace.
- Spacing: 4px / 8px base scale (`--sp-1` through `--sp-10`).
- Motion: 120ms–240ms easing respecting `prefers-reduced-motion`.
