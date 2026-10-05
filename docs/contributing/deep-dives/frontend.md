# Frontend

Find your way around `packages/frontend`, the app's React code, and the rules a new or restyled page must follow.

!!! info "Before you start"
    For people building or restyling a page in the app. Read the `packages/frontend` entry in [Repository map](../find-your-way/repo-map.md) first. About 10 minutes.

## The stack

React 19 with `react-router` 8, TanStack Query 5 for data from the server, Vite 8 and Tailwind 4. The workflow canvas uses `@xyflow/react`; text and code editors use Tiptap and CodeMirror 6; menus, popovers and selects use Radix UI. Each route has its own file under `src/pages/`, named after the record it shows (`AgentsPage.tsx`, `AgentDetailPage.tsx`), not after its URL.

## Pages follow two benchmarks

Two sample pages set the shape every page follows. Both are dev-only routes, built only from shipped components:

| Benchmark | Route | File | Shape |
|---|---|---|---|
| Listing | `/foundations/list` | `src/pages/foundations/samples/SampleListPage.tsx` | an in-page header with the main action, a row of stat tiles, a toolbar with filters, view and sort, tabs, a card grid or table, page numbers, and all four states (loading, empty, error, populated) |
| Detail | `/foundations/form` | `src/pages/foundations/samples/SampleFormPage.tsx` | a sticky header with the action buttons, a two-column grid of sections, a right-hand rail, and a sticky bar to discard changes |

The Agents pages (`/agents` and `/agents/:id`) were the benchmarks before these and still use the older shape; do not copy them. A new page matches its benchmark from the start.

`src/pages/page-conformance.test.ts` enforces this. Its rules fail on the old shapes: a raw hex colour, a hand-written table, textarea or label, a listing whose header sits in the app's top bar, and others. `ALLOW` lists the files that already broke a rule when the test went in. The list only shrinks: the test also fails when a listed file no longer breaks its rule, so the commit that fixes a page must delete its line. To see which pages still need work, read `ALLOW`.

Reusable parts live in `src/components/ui/`: `page-header.tsx`, `section.tsx`, `field.tsx`, `sticky-action-bar.tsx`, `rail-widget.tsx`, `meta-bar.tsx`, `stat-strip.tsx` and `stat-tile.tsx`, `card-grid.tsx`, `entity-card.tsx`, `data-table.tsx`, `list-toolbar.tsx`, `row-list.tsx`, `tabs.tsx`, `filter-chip.tsx`, `view-toggle.tsx`, `pagination.tsx`, `empty-state.tsx` and more. If you are writing layout markup that another page could use, it belongs there. Use the design tokens (type scale, spacing, radii, `shadow-card`) for every value: no hex colours and no plain Tailwind palette classes.

`layouts/AppShell.tsx` draws the top bar. A page sets what it shows with `usePageHeader(...)`: a listing sets nothing there and renders its own `PageHeader`; a detail page sets `back`, and the bar shows a breadcrumb such as *Home › Agents › New Agent*. The top bar never holds a page's main action.

## Data and API calls

There is no layer of custom hooks per resource. Pages call TanStack Query's `useQuery` and `useMutation` themselves. `src/lib/<resource>.ts` files hold plain, typed fetch functions that pages call inside those hooks.

`lib/api.ts` is the shared fetch wrapper for the session-authenticated `/api` surface:

- it sends the session cookie (`credentials: 'same-origin'`), and is never used for `/v1`;
- every request that changes something carries `X-Tamtree-Client: studio`, which forces a CORS preflight that the locked CORS origin then guards;
- error responses become a typed `ApiError`.

Logic that only derives or formats data, such as card summaries and totals, lives in its own plain module (`lib/*-card.ts`, `lib/*-rollup.ts`), not inside a component.

## Testing

Unit and component tests use Vitest and Testing Library, in `*.test.tsx` files next to the code they test.

End-to-end tests use Playwright and live in the repo-root `e2e/` folder, about a hundred specs. They need the dev stack running. The `*-shots.spec.ts` specs take screenshots; `make docs-shots` runs `docs-shots.spec.ts` to regenerate the screenshots in these docs. All specs share one dev workspace, so run them with `--workers=1` and do not assume another spec has left the data alone.

## The chat widget is a separate package

The embeddable chat widget, `packages/widget`, is built on Preact, not React, to stay under a 50 kB gzipped budget. CI checks the size with `pnpm --filter @tamtree/widget size`. It carries its own inline styles instead of the app's Tailwind tokens, and shares no components with `packages/frontend`, only the API. See [`packages/widget/README.md`](https://github.com/tamtree/tamtree/blob/main/packages/widget/README.md).

## Next

- [`packages/frontend/README.md`](https://github.com/tamtree/tamtree/blob/main/packages/frontend/README.md): the folders, one by one.
- [Gates and boundaries](../ship-it/gates.md): `pnpm lint`, `typecheck`, `test` and `build`, and the widget's size check.
- [Adding a node type](adding-a-node.md): the editor files a new step touches.
