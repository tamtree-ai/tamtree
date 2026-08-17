/**
 * The flow's runs, for the drawer's list view — owned by the editor rather
 * than by the drawer.
 *
 * Hoisted for the reason `useRunDrawer` and `useRunTree` already are: the
 * drawer has **two mount points** (a row of the canvas column, an overlay of
 * the whole editor grid), so pressing `⌘⇧F` unmounts it and remounts it
 * somewhere else. A cursor stack living inside the drawer would put a reader
 * on page 4 back on page 1 for having expanded the panel to read it.
 *
 * **D1 — keyset, not offset.** `GET /api/runs` pages by `r.id < :cursor` over
 * time-ordered uuid7 and returns no total, so this is `Pager` (Prev/Next) over
 * `useCursorPager` — never numbered pages. `pagination.tsx` states the rule:
 * if you cannot answer "which page of how many" truthfully, you want `Pager`.
 * The cost is accepted and named: the drawer cannot say "248 runs".
 */

import { useQuery } from '@tanstack/react-query';
import { useCallback, useEffect, useRef } from 'react';

import { listRuns, type StudioRun } from '../../lib/flows';
import { useCursorPager } from '../../lib/use-cursor-pager';

export interface UseRunListArgs {
  flowId: string;
  /** How many rows the drawer has room for — `runListPageSize`. */
  pageSize: number;
  /** Off while the drawer is collapsed or the list view is not showing: a
   *  surface nobody can see must not fetch, and must not poll. */
  enabled: boolean;
}

export interface RunListController {
  items: StudioRun[];
  /** First load only. A page *change* keeps the rows it has — see `isFetching`,
   *  which is what the pager disables itself on. */
  loading: boolean;
  isFetching: boolean;
  error: boolean;
  /** Rows from a previous successful page, still on screen behind an error.
   *  Blanking a table because one refetch failed throws away the thing the
   *  reader was looking at. */
  hasStaleRows: boolean;
  refetch: () => void;
  hasPrev: boolean;
  hasNext: boolean;
  prev: () => void;
  next: () => void;
}

export function useRunList({ flowId, pageSize, enabled }: UseRunListArgs): RunListController {
  const pager = useCursorPager();

  /* Page size is minted into the cursors, so changing it invalidates every
     cursor already on the stack. Resetting is the only honest response —
     `reset` is `useCallback`-stable precisely so it can sit in a dependency
     array without firing every render. */
  const { reset } = pager;
  useEffect(() => reset(), [pageSize, flowId, reset]);

  const runs = useQuery({
    queryKey: ['editor-runs', flowId, pageSize, pager.cursor ?? null],
    queryFn: () => listRuns({ flowId, limit: pageSize, cursor: pager.cursor }),
    enabled: enabled && Boolean(flowId),
    /* A key of its own rather than `/runs`'s: that page pages with
       `useInfiniteQuery` over a different shape, and two consumers sharing a
       key while disagreeing about what a "page" is would hand one of them the
       other's rows. */
    staleTime: 30_000,
    /* Keeps the previous page's rows on screen while the next one loads, so
       Next does not blink the table out and back. */
    placeholderData: (previous) => previous,
  });

  /* The last page that actually loaded. `placeholderData` covers a page still
     in flight, but a page that *fails* leaves react-query with no data at all
     — and blanking the table because one request failed throws away the thing
     the reader was looking at. Written during render the way `FlowEditorPage`
     already tracks the active run: idempotent, and nothing subscribes to it. */
  const lastGood = useRef<StudioRun[]>([]);
  if (runs.data) lastGood.current = runs.data.items;

  const next = useCallback(() => pager.next(runs.data?.next_cursor), [pager, runs.data]);

  return {
    items: runs.data?.items ?? (runs.isError ? lastGood.current : []),
    loading: runs.isLoading,
    isFetching: runs.isFetching,
    error: runs.isError,
    hasStaleRows: runs.isError && lastGood.current.length > 0,
    refetch: () => void runs.refetch(),
    hasPrev: pager.hasPrev,
    hasNext: Boolean(runs.data?.next_cursor),
    prev: pager.prev,
    next,
  };
}
