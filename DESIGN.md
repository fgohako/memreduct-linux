# Mem Reduct UI specification

## Visual direction

The PyQt6 control window uses a single-column layout (`376px` wide) on a dark charcoal canvas (`#151618`) separated by `1px` dividers (`#2E323A`). A stacked bar at the top shows active RAM, reclaimable cache, and free capacity, with chromatic color reserved strictly for memory thresholds (`#2EBE83` below 70%, `#E29A3B` at 70-89%, `#E35D52` at 90% and above).

## Color tokens

| Token | Value | OKLCH | Role |
| :--- | :--- | :--- | :--- |
| `color-bg` | `#151618` | `oklch(0.20 0.005 240)` | Window background |
| `color-surface` | `#1C1E22` | `oklch(0.235 0.006 240)` | Collapsible drawers and inputs |
| `color-surface-hover` | `#23262B` | `oklch(0.265 0.007 240)` | Control hover fill |
| `color-track` | `#25282E` | `oklch(0.275 0.007 240)` | Allocation bar trough |
| `color-border` | `#2E323A` | `oklch(0.32 0.008 240)` | Section hairlines and control edges |
| `color-text-primary` | `#EBEAE6` | `oklch(0.935 0.005 85)` | Labels and primary figures |
| `color-text-muted` | `#969BA4` | `oklch(0.68 0.01 240)` | Secondary labels |
| `color-cta-bg` | `#EBEAE6` | `oklch(0.935 0.005 85)` | Primary clean button fill |
| `color-cta-fg` | `#151618` | `oklch(0.20 0.005 240)` | Primary clean button text |
| `color-cache` | `#6F7785` | `oklch(0.57 0.018 250)` | Reclaimable cache segment |
| `color-normal` | `#2EBE83` | `oklch(0.71 0.12 162)` | Normal RAM state (<70%) and checkbox tick |
| `color-warning` | `#E29A3B` | `oklch(0.75 0.14 70)` | Warning RAM state (70-89%) |
| `color-danger` | `#E35D52` | `oklch(0.66 0.17 22)` | Critical RAM state (>=90%) and error border |

## Typography and spacing

- UI font: `Readex Pro`, `Rubik`, sans-serif
- Monospace font for tabular figures: `JetBrainsMono NF`, `Hack`, monospace
- Maximum font weight: `600` (`30px` percentage readout, `15px` title, `13px` controls, `12px` minimum for all secondary labels and PIDs)
- Layout spacing: `4px`, `8px`, `12px`, and `16px` outer margins
- Corner radii: `4px` on buttons and drawer panels; `2px` on checkboxes and the allocation bar

## Interaction states

- Controls define explicit default, hover, pressed, keyboard focus (`#2EBE83` border), and disabled states.
- Checkboxes render `memreduct/assets/check.svg` inside the checked indicator instead of relying on color alone.
- Interactive targets stay at least `26px` tall, with the primary Clean Memory button at `38px`.
- The status banner stays hidden at rest and appears only after a clean, process termination, or error.
