# Cargo Telemetry Design System (`DESIGN.md`)

## 1. Aesthetic Identity & `taste-skill` Dials
- **Direction:** **Cargo Telemetry Swiss-Editorial Cockpit** (Apple-grade spring physics & translucent control surfaces paired with chamfered physical waybill geometry).
- **`DESIGN_VARIANCE = 6`:** Asymmetric `5/7` and `4/8` bento grids with deliberate breathing room.
- **`MOTION_INTENSITY = 7`:** Interruptible spring physics (`stiffness: 350, damping: 20` buttons; `stiffness: 200, damping: 25` drawers; `stiffness: 400, damping: 15` stamps), reduced-motion fallback via `<MotionConfig reducedMotion="user">`.
- **`VISUAL_DENSITY = 7`:** High-signal logistics operations cockpit with `tabular-nums` telemetry.
- **Anti-Slop Invariants:** Zero purple/violet hues, zero mesh gradients, zero `transition: all`, zero unstyled `outline: none`, and zero raw hex codes inside component markup.

## 2. OKLCH Color System
- `--surface-canvas`: `oklch(0.985 0.004 85)` (Warm alabaster chalk)
- `--surface-card`: `oklch(1 0 0)` (Crisp paper white)
- `--surface-elevated`: `oklch(0.958 0.006 85)` (Subtle parcel craft tint)
- `--surface-glass`: `oklch(0.99 0.003 85 / 0.78)` (Translucent blurred dock/header)
- `--ink-primary`: `oklch(0.18 0.008 250)` (Deep graphite ink)
- `--ink-secondary`: `oklch(0.42 0.01 250)`
- `--ink-muted`: `oklch(0.56 0.01 250)`
- `--border-hairline`: `oklch(0.89 0.008 85)`
- `--signal-high`: `oklch(0.56 0.21 28)` (Signal Vermilion) & wash `oklch(0.96 0.03 28)`
- `--signal-medium`: `oklch(0.62 0.16 68)` (Amber Ochre) & wash `oklch(0.97 0.04 75)`
- `--signal-low`: `oklch(0.52 0.13 162)` (Pine Emerald) & wash `oklch(0.96 0.03 162)`
- `--signal-info`: `oklch(0.48 0.15 245)` (Cargo Cobalt) & wash `oklch(0.96 0.03 245)`

## 3. Typography
- **Display:** `Space Grotesk` (`letter-spacing: -0.025em`, `text-wrap: balance`, fluid `clamp()` sizing)
- **Body / UI:** `Plus Jakarta Sans` (`max-width: 65ch` prose discipline)
- **Telemetry:** `JetBrains Mono` (`font-variant-numeric: tabular-nums`)
