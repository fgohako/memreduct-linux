# Design system: Mem Reduct

## 1. Direction

- Theme: Telemetry Ledger (precision Linux hardware instrument)
- Artifact type: Operational desktop system utility (PyQt6 on Wayland)
- Adjectives: Uncluttered, Legible, Direct, Tactile, High-density
- Default refused: Stacked `#0f1117` / `#161922` cards with uppercase eyebrow labels, emerald CTA slab, pill status badges, and nested process cards.
- Signature move: Unified hairline-ruled telemetry ledger anchored by a proportional memory allocation strip (`Active` + `Reclaimable cache` + `Free`) and a high-contrast bone hardware trigger button so chromatic color encodes memory state only.

## 2. Tokens

| Token | Value | OKLCH | Role |
| :--- | :--- | :--- | :--- |
| `color-bg` | `#151618` | `oklch(0.20 0.005 240)` | Matte charcoal window canvas |
| `color-surface` | `#1C1E22` | `oklch(0.235 0.006 240)` | Collapsible drawers and input wells |
| `color-surface-hover` | `#23262B` | `oklch(0.265 0.007 240)` | Control hover surface |
| `color-track` | `#25282E` | `oklch(0.275 0.007 240)` | Allocation track trough |
| `color-border` | `#2E323A` | `oklch(0.32 0.008 240)` | 1px section hairlines and control edges |
| `color-text-primary` | `#EBEAE6` | `oklch(0.935 0.005 85)` | Primary labels and telemetry figures |
| `color-text-muted` | `#969BA4` | `oklch(0.68 0.01 240)` | Secondary captions and ledger keys |
| `color-cta-bg` | `#EBEAE6` | `oklch(0.935 0.005 85)` | Primary action button fill |
| `color-cta-fg` | `#151618` | `oklch(0.20 0.005 240)` | Primary action button ink |
| `color-cache` | `#6F7785` | `oklch(0.57 0.018 250)` | Reclaimable cache segment on map strip |
| `color-normal` | `#2EBE83` | `oklch(0.71 0.12 162)` | Healthy RAM state (<70%) and checked mark |
| `color-warning` | `#E29A3B` | `oklch(0.75 0.14 70)` | Elevated RAM state (70-89%) |
| `color-danger` | `#E35D52` | `oklch(0.66 0.17 22)` | Critical RAM state (>=90%) and error border |

## 3. Typography, Spacing, and Geometry

- UI sans: `Readex Pro`, `Rubik`, sans-serif
- Telemetry monospace (tabular figures): `JetBrainsMono NF`, `Hack`, monospace
- Weight ceiling: `600` (no `700`/`800`/`900` weights; scale and contrast carry hierarchy)
- Size floor: `12px` minimum for all captions, metadata, and process PIDs (`30px` hero percentage, `15px` title, `13px` controls/CTA, `12px` ledger rows)
- Spacing scale: `4px`, `8px`, `12px`, `16px` (`16px` outer margin; every leading and trailing edge aligns on the `16px` ledger grid)
- Corner radii: `4px` (buttons, spinboxes, drawer containers) and `2px` (allocation strip, checkboxes)

## 4. Accessibility & Interaction States

- Every button, checkbox, and spinbox defines default, hover, pressed, keyboard focus (`#2EBE83` border), and disabled styles.
- Checkboxes render a geometric tick (`memreduct/assets/check.svg`) in addition to fill color.
- Interactive targets meet at least `26px` height (`38px` primary button).
- Status banner stays hidden at rest and appears only to report an action, error, or auto-clean result.

## 5. Slop Audit Status

- Verified against `/anti-slop`, `/unslop-ui`, `/antislop-ui`, `/anti-ui-slop`, `/frontend-design-deslop`, `/humanizer`, and `/antialgorithm`.
- Zero emojis, zero uppercase eyebrow labels, zero interpunct separators, zero stacked or nested cards, zero decorative glows or gradients, zero idle fake-status banners, and zero sub-12px text.
