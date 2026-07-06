# Frontend design-system alignment

Review of the P2.1 frontend (`packages/frontend`) against the `demo/v2.0`
design reference (in the planning repo: `demo/v2.0/assets/tamtree.css` +
`shell.js`). The tech stack was reviewed alongside and needs no changes — this
doc tracks **design-fidelity** gaps only. Tracked in ROADMAP.md as **P2.1a**;
do this pass before more screens are built on these primitives, so the fixes
land once instead of per-screen.

## Tech stack — accepted as-is

No replacements warranted. Vite + React 19 + TS, React Router + TanStack Query,
Tailwind v4 with `@theme inline` over the v2.0 tokens, `@xyflow/react` v12,
hand-rolled shadcn-style primitives, lucide-react. Two forward-looking notes
(not part of P2.1a):

- **Overlay primitives:** the param panel (P2.5), inbox approvals (P4.6), and
  import wizards (P9.4) need selects, dialogs, dropdowns, and toasts. Do not
  hand-roll those — add Radix / Base UI (or real shadcn) when they land.
- **Charts / SSE:** no library needed. Dashboard charts are hand-built SVG in
  the demo (until P9.5); SSE uses native `EventSource`.

## Fidelity gaps (the P2.1a checklist)

Because the app is React + Tailwind, the demo's exact HTML/classes can't carry
over verbatim — fidelity comes from **tokens, metrics, and screenshot parity**
(headless-Chrome shots in both light and dark, per CLAUDE.md).

1. **Complete the token set** — `src/index.css` is missing, vs the v2.0 set:
   the whole `--serious/*` status triple (degraded/at-risk states across evals,
   guardrails, runs), `--neutral-soft`, `--grid`, the `--series-1..5` dataviz
   palette, `--shadow` / `--shadow-lg`, and `--sidebar-w`. Add all of them and
   expose the status/series ones through `@theme inline`.

2. **Fix drifted dark-mode status colors** — copy the demo's values
   byte-for-byte (they were CVD-validated; the app re-derived them slightly
   off):
   - `--critical-soft` `#3d1414` → `#3b1414`
   - `--critical-ink` `#e06a6a` → `#ee7a7a`
   - `--running-soft` `#12263d` → `#152741`
   - `--running-ink` `#6aa5e8` → `#77aef0`

3. **Add a forced-theme override** — pair `prefers-color-scheme` with
   `:root[data-theme="dark"]` / `:root:not([data-theme="light"])` blocks (as the
   demo does) so a theme toggle can win over the OS. Today the app only honors
   the OS.

4. **Adopt the demo type scale** — biggest "doesn't look like the screens"
   item. Demo: body 14px, nav/buttons 13.5px/600, card titles 14.5px/650. App
   rides Tailwind defaults: 16px base, `CardTitle` at `text-lg` (18px), buttons
   `font-medium` (500). Set base 14px and align the component sizes/weights.

5. **Rename button variants to the demo vocabulary** — demo:
   `primary / ghost (bordered) / soft (brand-soft) / danger (critical-soft)`,
   radius 8px. App: `primary / secondary / ghost (borderless) / destructive
   (solid critical)`, radius 7px. The `soft` variant is missing and `ghost`
   means something different — that mismatch will cause porting errors on every
   future screen. Match the demo names + metrics.

6. **Bring the shell chrome up to `shell.js`** (`src/layouts/AppShell.tsx`):
   - Sidebar header: the tree logo SVG + workspace name (app uses a plain "T"
     box).
   - Topbar: breadcrumbs, the ⌘K searchbox, help + avatar (app has a static
     "Workspace" label + email + sign-out).
   - Sidebar footer: the user/avatar block (app puts Settings there).
   - Faithful already: nav grouping, brand-soft active pill, phase-gated nav
     items (Inbox/Templates/Feedback/Credentials/Widgets join as their phases
     land) — keep.

7. **Match the login split layout** (`src/pages/LoginPage.tsx`) — `login.html`
   is a split `auth-page`: brand side panel with a customer quote (`auth-side`)
   + the form panel. App is a centered card. Copy and form structure otherwise
   already match.

8. **Card shadow** — demo cards use `box-shadow: var(--shadow)` (warm-tinted,
   swaps in dark mode); the app's `shadow-sm` is Tailwind's cool gray and
   doesn't adapt. Falls out of item 1 once `--shadow` exists.

9. **Icon weight** — lucide at default `strokeWidth={2}` reads heavier than the
   demo's 16px / 1.6-stroke set. Either set `strokeWidth={1.6}` globally, or
   lift the demo's inline SVGs into an `icons.tsx` for pixel-identical nav.

## Definition of done

- `src/index.css` tokens are a superset of `demo/v2.0/assets/tamtree.css`, with
  dark-mode status values identical and a working forced-theme override.
- Button variants, base type scale, card shadow, shell chrome, and login layout
  match the reference screens under side-by-side headless-Chrome screenshots in
  both light and dark.
- No regression to the existing vitest suite.
