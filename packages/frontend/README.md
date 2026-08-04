# `packages/frontend` (`@tamtree/frontend`)

The Studio — the React app every non-CLI user drives. 37 routes over one
FastAPI-backed session, a flow canvas editor, and 393 files (~71,800 lines)
of TypeScript. React 19, `react-router` 8, TanStack Query 5 for server state,
Vite 8 + Tailwind 4, `@xyflow/react` for the canvas, `@tiptap` and CodeMirror 6
for editing surfaces, Radix UI primitives.

## What's here

- `src/pages/` — one file per route (`AgentsPage.tsx`, `AgentDetailPage.tsx`,
  …), flat rather than nested by folder.
- `src/components/` — `ui/` (59 design-system primitives — see below), plus
  feature groupings (`agents/`, `attachments/`, `create/`, `editor/`,
  `fields/`) and top-level pieces (`AuthLayout.tsx`, `AgentTracePanel.tsx`).
- `src/layouts/AppShell.tsx` — owns the page `<h1>` and nav via
  `usePageHeader(...)`; pages never render their own back-link or duplicate
  heading.
- `src/lib/` — one pure, typed fetch module per resource (mirrors the API,
  e.g. `agents.ts`, `flows.ts`), plus `api.ts` (fetch wrapper, cookie session
  auth, `X-Tamtree-Client: studio` header, typed `ApiError`), `session.tsx`,
  `theme.ts`, `dialog-stack.ts`, `focus-trap.ts`, `use-cursor-pager.ts`.
- `src/hooks/` — currently just `useRunStream.ts`, the run-log SSE hook.
- `src/ask/`, `src/editor/`, `src/trust/` — feature-specific subtrees.
- `App.tsx` — the 37-route table.

## The design system

Enforced, not just conventional — two Claude Code skills (`detail-page`,
`listing-page`) codify it against this package directly. The benchmarks:
`AgentDetailPage.tsx` (`/agents/:id`) for detail pages, `AgentsPage.tsx`
(`/agents`) for listing pages. Not every page has been retrofitted to match
yet — `KnowledgeDetailPage`, `PolicyDetailPage`, `RunDetailPage`,
`SkillDetailPage` are the named non-conforming detail pages; most listing
pages besides `AgentsPage` are partial or unmigrated. See
[docs/internals/frontend.md](../../docs/internals/frontend.md) for the fuller
design-system writeup.

Shared primitives live in `src/components/ui/`: `page-header.tsx`,
`section.tsx`, `sticky-action-bar.tsx`, `rail-widget.tsx`, `meta-bar.tsx`,
`stat-strip.tsx`/`stat-tile.tsx`, `card-grid.tsx`, `entity-card.tsx`,
`list-toolbar.tsx`, `row-list.tsx`, `tabs.tsx`, `filter-chip.tsx`,
`view-toggle.tsx`, `empty-state.tsx`, and more. Design tokens (type scale,
spacing, radii, `shadow-card`) are normative — no raw hex, no bare Tailwind
palette classes.

## State/API pattern

TanStack Query is used directly in page components (`useQuery`/`useMutation`)
— there is no per-resource custom-hook wrapper layer. Instead, `src/lib/*.ts`
files hold pure typed fetch functions the pages call inside `useQuery`
themselves. Derived/presentational logic (card summaries, rollups) lives in
dedicated pure `lib/*-card.ts`/`*-rollup.ts` files.

## Testing

Vitest + Testing Library for unit/component tests, colocated as
`*.test.tsx` next to source. Playwright e2e specs live in the repo-root
`e2e/` directory (33 specs), including screenshot/visual specs
(`*-shots.spec.ts`); they run `--workers=1` against a shared dev workspace.

## Depends on / depended on by

Talks only to the server's HTTP API — no other `packages/*` is a runtime
dependency. `packages/widget` shares no code with it (see that package's
README).

## Start here

`App.tsx` for the route table, then `AgentsPage.tsx` + `AgentDetailPage.tsx`
as the design-system benchmarks before touching any other page.
