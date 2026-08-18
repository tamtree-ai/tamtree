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
 * Three decisions are enforced here rather than in the view:
 *
 * - **D1 — keyset, not offset.** `GET /api/runs` pages by `r.id < :cursor` over
 *   time-ordered uuid7 and returns no total, so this is `Pager` (Prev/Next)
 *   over `useCursorPager` — never numbered pages. `pagination.tsx` states the
 *   rule: if you cannot answer "which page of how many" truthfully, you want
 *   `Pager`. The cost is accepted and named: the drawer cannot say "248 runs".
 * - **B3 — the filters are URL params**, prefixed so they cannot collide with
 *   the editor's own (`?run=`, `?node=`). Same reason `/runs` does it: a
 *   filtered list is a link you can send someone.
 * - **B6 — the list never moves under the cursor.** A run that starts while
 *   you are reading does not shove the page down; it becomes a quiet
 *   affordance you click. That affordance is the honest version of the
 *   substitution the editor used to perform silently.
 */

import { useQuery } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

import { RUN_WINDOW_DEFAULT_DAYS } from '../../components/runs/run-filters';
import { listRuns, type StudioRun } from '../../lib/flows';
import { useCursorPager } from '../../lib/use-cursor-pager';
import { useEditorParams } from '../use-editor-run';
import { MOVING_STATUSES } from './run-list';

/** Prefixed, so the drawer's filters can never be mistaken for the editor's
 *  own params — and so `?run=` survives every one of them. */
export const STATUS_PARAM = 'runStatus';
export const TRUST_PARAM = 'runTrust';
export const SINCE_PARAM = 'runSince';

/** Matches `/runs`: fast enough that a run you started looks live, slow enough
 *  that a drawer left open all afternoon is not a poll storm. React Query does
 *  not poll a hidden tab unless asked to, which is the other half of B6. */
const LIVE_POLL_MS = 2000;

export interface RunListFilterState {
  status: string;
  trust: string;
  /** Days ago, or `null` for "any time". Defaults to 30 — the resting window,
   *  which is why a chip does not light up for it. */
  since: number | null;
  /** Whether anything is narrowing the list, which decides which empty state
   *  is the truthful one. */
  active: boolean;
  setStatus: (value: string) => void;
  setTrust: (value: string) => void;
  setSince: (value: string) => void;
  clear: () => void;
}

export interface UseRunListArgs {
  flowId: string;
  /** How many rows the drawer has room for — `runListPageSize`. */
  pageSize: number;
  /** Off while the drawer is collapsed: a surface nobody can see must not
   *  fetch, and must not poll. */
  enabled: boolean;
}

export interface RunListController {
  items: StudioRun[];
  /** First load only. A page *change* keeps the rows it has. */
  loading: boolean;
  isFetching: boolean;
  error: boolean;
  /** Rows from a previous successful page, still on screen behind an error. */
  hasStaleRows: boolean;
  refetch: () => void;
  hasPrev: boolean;
  hasNext: boolean;
  prev: () => void;
  next: () => void;
  filters: RunListFilterState;
  /**
   * B6: runs that have appeared since this page was adopted, held back rather
   * than inserted. Empty unless you are on the first page — every other page
   * is fixed by its cursor and cannot move.
   */
  newer: StudioRun[];
  /** Let the held-back runs in. */
  showNewer: () => void;
}

export function useRunList({ flowId, pageSize, enabled }: UseRunListArgs): RunListController {
  const { params, setParams } = useEditorParams();
  const pager = useCursorPager();

  const status = params.get(STATUS_PARAM) ?? '';
  const trust = params.get(TRUST_PARAM) ?? '';
  const sinceParam = params.get(SINCE_PARAM);
  const since =
    sinceParam === null ? RUN_WINDOW_DEFAULT_DAYS : sinceParam === '' ? null : Number(sinceParam);
  const filtersActive = Boolean(status) || Boolean(trust) || since !== RUN_WINDOW_DEFAULT_DAYS;

  /* Page size and filters are both minted into the cursors on the stack, so
     changing either invalidates every one of them. Resetting is the only
     honest response — `reset` is `useCallback`-stable precisely so it can sit
     in a dependency array without firing every render. */
  const { reset } = pager;
  useEffect(() => reset(), [pageSize, flowId, status, trust, since, reset]);

  const runs = useQuery({
    queryKey: ['editor-runs', flowId, pageSize, status, trust, since, pager.cursor ?? null],
    queryFn: () =>
      listRuns({
        flowId,
        limit: pageSize,
        cursor: pager.cursor,
        status: status || undefined,
        trustStatus: trust || undefined,
        since: since ?? undefined,
      }),
    enabled: enabled && Boolean(flowId),
    /* A key of its own rather than `/runs`'s: that page pages with
       `useInfiniteQuery` over a different shape, and two consumers sharing a
       key while disagreeing about what a "page" is would hand one of them the
       other's rows. */
    staleTime: 30_000,
    /* Keeps the previous page's rows on screen while the next one loads, so
       Next does not blink the table out and back. */
    placeholderData: (previous) => previous,
    /* B6: poll only while something in view is still moving. A page of
       finished runs is finished — re-reading it every two seconds would be a
       request per reader per two seconds to learn nothing. */
    refetchInterval: (query) =>
      (query.state.data?.items ?? []).some((run) => MOVING_STATUSES.has(run.status))
        ? LIVE_POLL_MS
        : false,
  });

  /* The last page that actually loaded. `placeholderData` covers a page still
     in flight, but a page that *fails* leaves react-query with no data at all
     — and blanking the table because one request failed throws away the thing
     the reader was looking at. Written during render the way `FlowEditorPage`
     already tracks the active run: idempotent, and nothing subscribes to it. */
  const lastGood = useRef<StudioRun[]>([]);
  if (runs.data) lastGood.current = runs.data.items;
  const fetched = runs.data?.items ?? (runs.isError ? lastGood.current : []);

  /* B6 — the anchor. The newest run this reader has agreed to see. Anything
     above it in a fresh first page is held back and offered, so a schedule
     firing mid-read cannot push the row under the pointer down by one.
     Deeper pages need none of this: a cursor fixes its window by definition. */
  const onFirstPage = pager.cursor === undefined;
  const [anchorId, setAnchorId] = useState<string | null>(null);
  const anchorAt = onFirstPage && anchorId ? fetched.findIndex((run) => run.id === anchorId) : 0;
  /* An anchor that is no longer on the page — paged past, purged, or filtered
     out — cannot hold anything back, so the fresh page is adopted whole. */
  const holding = anchorAt > 0;
  const newer = useMemo(() => (holding ? fetched.slice(0, anchorAt) : []), [holding, fetched, anchorAt]);
  const items = holding ? fetched.slice(anchorAt) : fetched;

  /* Whenever the list becomes the thing on screen again — the drawer opens,
     or the reader comes back from a run — the newest run is what they asked
     to see. Otherwise their own test run would greet them as "1 new run". */
  useEffect(() => {
    if (!enabled) setAnchorId(null);
  }, [enabled]);
  useEffect(() => {
    if (enabled && anchorId === null && fetched.length > 0) setAnchorId(fetched[0].id);
  }, [enabled, anchorId, fetched]);

  const next = useCallback(() => pager.next(runs.data?.next_cursor), [pager, runs.data]);

  const setParam = useCallback(
    (key: string, value: string | null) => setParams({ [key]: value }),
    [setParams],
  );

  return {
    items,
    loading: runs.isLoading,
    isFetching: runs.isFetching,
    error: runs.isError,
    hasStaleRows: runs.isError && lastGood.current.length > 0,
    refetch: () => void runs.refetch(),
    hasPrev: pager.hasPrev,
    hasNext: Boolean(runs.data?.next_cursor),
    prev: pager.prev,
    next,
    filters: {
      status,
      trust,
      since,
      active: filtersActive,
      setStatus: (value) => setParam(STATUS_PARAM, value || null),
      setTrust: (value) => setParam(TRUST_PARAM, value || null),
      // "" is a real choice here — "any time" — so it is written, not dropped.
      setSince: (value) =>
        setParams({ [SINCE_PARAM]: value === String(RUN_WINDOW_DEFAULT_DAYS) ? null : value }),
      clear: () => setParams({ [STATUS_PARAM]: null, [TRUST_PARAM]: null, [SINCE_PARAM]: null }),
    },
    newer,
    showNewer: () => setAnchorId(fetched[0]?.id ?? null),
  };
}
