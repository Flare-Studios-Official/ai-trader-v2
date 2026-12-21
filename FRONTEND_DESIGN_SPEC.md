# AI Trader V2 — Frontend Design Specification

## Visual Direction
- **Aesthetic:** Restrained Liquid Glass / glassmorphism with a refined violet accent (`#8b5cf6` dark / `#6d28d9` light).
- **Hierarchy:** Clean, high-contrast financial typography (`Inter` for UI, `JetBrains Mono` with `tabular-nums` for prices, P&L, timestamps, and metrics).
- **Restraint:** Subtle borders, controlled blur (`14px–16px`), soft shadows, zero excessive glow or gaming clutter.

## Themes
- **Dark mode** (primary design target): canvas `#09090f`, subtle glass surfaces, crisp emerald/red semantic tones.
- **Light mode**: canvas `#f4f5f9`, high-contrast slate ink, matching glass elevation.
- **System theme**: tracks `prefers-color-scheme`.
- Switching applies globally across all routes, modals, charts, and tooltips via CSS custom properties and `useTheme`.

## Responsive Breakpoints
- **Desktop / Laptop (`lg+`):** Persistent left sidebar (`248px`), sticky top header, multi-column grids.
- **Tablet / iPad 10th Gen (`md`–`lg`):** Collapsible slide-over navigation drawer, generous touch targets (`min-h-[40px]`–`46px`), scrollable tables.
- **Mobile / Android (`< md`):** Slide-over drawer + fixed bottom quick-navigation bar (Home, Live, Replay, Trades, Analytics), safe-area inset padding, horizontally scrollable data tables.

## Global Shell
- Top header displays page title, **Live Paper / Replay** account mode toggle, backend connection badge, optional **Preview Demo** toggle (only when `VITE_API_BASE_URL` is blank), and theme toggle.
- Persistent **DEMO DATA · PREVIEW MODE** banner when preview data is active.
- Sidebar safety footer explicitly shows **Real Trading: DISABLED** and notes the locked **7s** backend scheduler interval.

## Auto Trade Interaction Specification
Clicking **Turn on Auto Trade** opens a modal with **exactly 7 choices**:
1. `NIFTY`
2. `SENSEX`
3. `BANKEX`
4. `BANKNIFTY`
5. `Choose the best`
6. `Trade when market is open with auto select`
7. `Trade when market open` → opens a second popup with checkboxes for `NIFTY`, `SENSEX`, `BANKNIFTY`, `BANKEX` and **Confirm** / **Cancel** actions.

Clicking **Turn OFF** opens a confirmation modal explaining that new entries are stopped while any existing open position remains open and managed by the backend.
