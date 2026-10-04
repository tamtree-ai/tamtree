# Frontend

*For: developers building or restyling a Studio page. · Assumes: you've read
[Repository map](../find-your-way/repo-map.md)'s entry for `packages/frontend`.*

React 19, `react-router` 8, TanStack Query 5 for server state, Vite 8 +
Tailwind 4, `@xyflow/react` for the flow canvas, `@tiptap` and CodeMirror 6
for editing surfaces, Radix UI primitives. 37 routes, one file per route
under `src/pages/`, organized by resource area rather than URL depth.

## The design system is enforced, not just conventional

Two benchmark pages carry the whole pattern, and everything else is judged
against them:

- **Detail pages** — `AgentDetailPage.tsx` (`/agents/:id`): hero, two-column
  grid, sections, a right rail, a sticky save bar.
- **Listing pages** — `AgentsPage.tsx` (`/agents`): shell header + lede, a
  stat strip, a toolbar, tabs, a card grid or table, and all four states
  (loading, empty, error, populated).

Not every page has been retrofitted yet. Named non-conforming detail pages:
`KnowledgeDetailPage`, `PolicyDetailPage`, `RunDetailPage`, `SkillDetailPage`.
Most listing pages besides `AgentsPage` are partial (`ToolsPage`,
`KnowledgePage`, `SkillsPage`) or unmigrated (`AssetsPage`, `FlowsPage`,
`MemoriesPage`, `PersonasPage`, `ModelsPage`, `CredentialsPage`,
`EvalsPage`, `RunsPage`, `TemplatesPage`, `PluginsPage`, `ProposalsPage`,
`WidgetsPage`). This is a retrofit backlog, not a set of exceptions — a new
listing or detail page is expected to match the benchmark from the start.

The two Claude Code skills that encode this (`detail-page`, `listing-page`)
reference this package directly and are the fuller spec for both patterns;
this page is the orientation, not a restatement.

Shared primitives live in `src/components/ui/` (59 files): `page-header.tsx`
(the hero), `section.tsx`, `sticky-action-bar.tsx`, `rail-widget.tsx`,
`meta-bar.tsx`, `stat-strip.tsx`/`stat-tile.tsx`, `card-grid.tsx`,
`entity-card.tsx`, `list-toolbar.tsx`, `row-list.tsx`, `tabs.tsx`,
`filter-chip.tsx`, `view-toggle.tsx`, `empty-state.tsx`, and more. Design
tokens (type scale, spacing rhythm, radii, `shadow-card`) are normative —
nothing raw, no hex, no bare Tailwind palette classes. `layouts/AppShell.tsx`
owns the page `<h1>` and nav via `usePageHeader(...)`; a page never renders
its own back-link or a second heading.

## State and API pattern

No custom-hook-per-resource layer. TanStack Query's `useQuery`/`useMutation`
are called directly in page components; `src/lib/<resource>.ts` files hold
pure, typed fetch functions the pages call inside those hooks (`lib/api.ts`
is the shared fetch wrapper — cookie session auth, `X-Tamtree-Client: studio`
header, a typed `ApiError`). Derived or presentational logic — card
summaries, rollups — lives in dedicated pure `lib/*-card.ts`/`*-rollup.ts`
files rather than inline in the component.

## Testing

Vitest + Testing Library for unit/component tests, colocated as
`*.test.tsx` next to source. Playwright e2e specs live in the repo-root
`e2e/` directory (33 specs), including screenshot/visual specs
(`*-shots.spec.ts` — the harness [Phase 6](../../developer-guide/package/index.md) of the
docs-completeness project builds on). Specs run `--workers=1` against a
shared dev workspace, so tests must not assume isolation from each other's
data.

## Not `packages/widget`

The embeddable chat widget is a separate package on Preact, not React,
built specifically to stay under a 50 kB gzip budget, with its own inlined
styles rather than shared Tailwind/design tokens. It shares no components
with this package — only the backend API contract. See
[`packages/widget/README.md`](https://github.com/tamtree/tamtree/blob/main/packages/widget/README.md).

## See also

- [`packages/frontend/README.md`](https://github.com/tamtree/tamtree/blob/main/packages/frontend/README.md)
  — directory-level orientation.
- [Gates and boundaries](../ship-it/gates.md) — `pnpm lint`/`typecheck`/
  `test`/`build`, and the widget's size gate.
