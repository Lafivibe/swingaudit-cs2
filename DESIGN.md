# DESIGN.md — SwingAudit · CS2 选手观察室 (Survey Atlas Edition)

## 1. Visual Direction
- **Style**: Warm Archival Print Ledger & Minimalist Data Journalism (`Survey Atlas`).
- **Surface Philosophy**: Calm, high-legibility light paper ground (`#f4efe4`) paired with crisp lighter editorial leaves (`#fbf8f1`) and subtle neutral tint steps (`#ece4d3`) — never dark slate blue (`#0b0f17` / `#0F172A`), never neon glows, never multi-color rainbow borders.
- **Motion & Power Restraint**: Zero continuous WebGL/Canvas shader loops; subtle CSS transitions (`150ms ease`) only on explicit user interaction.

## 2. Locked `:root` Semantic Tokens
| Token | Value | Role |
| :--- | :--- | :--- |
| `--bg-canvas` / `--ink` | `#f4efe4` | Primary archival paper canvas |
| `--bg-surface` / `--paper` | `#fbf8f1` | Elevated content sheets & data tables |
| `--bg-elevated` / `--ink-2` | `#ece4d3` | Secondary neutral tint / recessed bars |
| `--text-primary` / `--chalk` | `#201c17` | Primary sepia-charcoal typography (>13:1 contrast) |
| `--text-secondary` | `#4a4236` | Body copy and table metadata |
| `--text-muted` / `--mute` | `#706657` | Secondary captions & timestamps |
| `--border-subtle` / `--line` | `#dcd1bc` | Hairline `1px solid` structural dividers |
| `--border-strong` / `--line-2` | `#bfb299` | Interactive control borders & emphasis rules |
| `--signal` | `#9e3b22` | Single primary accent (madder vermilion, muted saturation) |
| `--ct` | `#2c4d69` | Semantic CT-side ink (restricted strictly to CT/T splits) |

## 3. Typography & Numeric Discipline
- **Display / Headings**: `'Newsreader Variable'`, `'Source Han Serif SC'`, `'Noto Serif SC'`, serif.
- **Body / UI**: `'Inter'`, `'HarmonyOS Sans SC'`, `'PingFang SC'`, `'Noto Sans SC'`, sans-serif.
- **Data / Monospace**: `'IBM Plex Mono'`, `'Consolas'`, monospace with `font-variant-numeric: tabular-nums` enforced on all ratings, map counts, ranks, scores, and deltas.

## 4. Anti-Slop Guardrails
1. Single primary accent (`--signal`) per viewport; no red/yellow/blue multi-border cards or thick rounded `side-tab` bars.
2. No `card-in-card` nested border stacking; separate sections with `1px` hairlines and surface tint contrast.
3. No decorative corner micro-labels, no boilerplate AI slogans, and no redundant bottom takeaway strips.
4. Route-level code splitting (`React.lazy`) for IF-line replay, Rankings/VRS, Data Library, and Markdown rendering (`vendor-markdown`) to keep initial bundle light and fast.
