# `packages/widget` (`@tamtree/widget`)

The embeddable chat widget — a drop-in surface backed by a crew workflow that
any external website can embed. Talks directly to Tamtree's public,
cross-origin, header-authenticated `/v1` run-stream API; no separate backend
service. See [docs/user-guide/workspace/widget.md](../../docs/user-guide/workspace/widget.md) for the
embedding contract from the outside.

## Build

Vite library mode (`vite.config.ts`) builds two targets from `src/index.ts`:
an ES module (`dist/tamtree-widget.js`) and a self-initializing IIFE
(`dist/tamtree-widget.iife.js`) with Preact inlined — "a customer page loads
exactly one script and the runtime makes zero external requests beyond the
Tamtree API." The IIFE auto-boots off `document.currentScript` when embedded
as `<script src=".../tamtree-widget.js" data-widget-id="…" defer>`. The API
serves the bundle at `GET /widget.js`; a first-party hosted iframe variant
(`/widget/<widget-id>/embed`) and a React-mountable variant load the same
script.

`scripts/check-size.mjs` (`pnpm size`) is a CI gate: the gzipped IIFE must
stay under a **50 kB** budget.

## Why it's not `packages/frontend`

Fully standalone on purpose. It uses **Preact**, not React, specifically to
stay tiny, and inlines its own styles (`src/styles.ts`) rather than sharing
Tailwind/design tokens with the Studio. It shares no components with
`packages/frontend/src/components/ui/` — the two packages share only the
backend API contract, built and versioned independently.

## What's here

`index.ts` (public entry + auto-init), `bootstrap.tsx` (script-tag option
parsing, style injection, mount/unmount lifecycle), `Widget.tsx` (the Preact
UI), `api.ts` (config fetch), `chat.ts`/`stream.ts` (message + streaming
logic), `visitor.ts` (visitor/session handling), `markdown.ts` (message
rendering), `types.ts` (`WidgetConfig`/`WidgetOptions`/`WidgetDisplayConfig`).

## Start here

`bootstrap.tsx` for how a page ends up with a mounted widget, then
`Widget.tsx` for the UI itself.
