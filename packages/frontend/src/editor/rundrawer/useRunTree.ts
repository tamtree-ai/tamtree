/**
 * Everything the run drawer's body knows, owned by the editor rather than by
 * the body.
 *
 * Two reasons it is a hook up here and not `useState` down there:
 *
 * 1. **The drawer has two mount points.** Docked it is a row of the canvas
 *    column; expanded it is an overlay of the whole editor grid. Those are
 *    different places in the React tree, so pressing `F` unmounts the drawer and
 *    remounts it — and a tree whose expanded rows, filter and detail view lived
 *    inside it would reset every time someone looked closer. Same argument
 *    `useRunDrawer` already makes for the mode and the height.
 * 2. **Selection is the editor's, not the tree's** (A5). There is exactly one
 *    selection in this editor: clicking a tree row whose step is on this canvas
 *    selects the tile and opens the inspector, and selecting the tile highlights
 *    the row. That only works if the tree reads and writes the canvas's own
 *    selection state rather than keeping a second one that looks like it.
 *
 * The one piece of state the tree *does* own is `focusPath` — which row the
 * detail pane is answering about. It is not the same thing as the canvas
 * selection, because a row can have no canvas node at all: a step inside a
 * sub-flow, a loop pass, the run root. Those rows are readable in full and
 * change nothing on the graph, which is the honest behaviour — selecting a tile
 * that is not the thing you clicked would be worse than selecting nothing.
 */

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

import { getRunSteps } from '../../lib/flows';
import type { RunProgress } from '../run';
import type { NodeRunFact } from '../run-graph';
import type { DetailContext, DetailView } from './run-detail';
import {
  ancestorIds,
  buildRunTree,
  deepestFailure,
  settleRunningRows,
  type RunNode,
} from './run-tree';
import {
  CHILD_PAGE,
  groupIds,
  isExpanded,
  visibleRows,
  type ExpandOverrides,
  type VisibleRow,
} from './tree-state';

/** How often a live run's step rows are re-read. The SSE stream already drives
 *  the tiles and the progress bar; what it cannot describe is the run's *shape*
 *  — nesting, loop passes, per-step counts — which only `run_steps` carries. A
 *  second and a half is faster than a person can read a new row and slow enough
 *  that a long run is not a poll storm. */
const LIVE_POLL_MS = 1500;

/** What joins the canvas's node ids into the single string the tree memo
 *  depends on. A NUL, because no node id can contain one — but written as an
 *  escape: the literal byte sat in the source until now, which made git treat
 *  this whole file as binary and print `Bin 13636 -> 17545 bytes` where a diff
 *  belongs. Same value, same behaviour, reviewable. */
const ID_SEP = '\0';

export interface UseRunTreeArgs {
  /** The run the drawer is showing: the live one, or the flow's last one. */
  runId: string | null;
  /** The live run, when this session started it. Null when the drawer is
   *  showing history, which is the normal case after a reload. */
  live: RunProgress | null | undefined;
  /** The ids of the nodes on this canvas — what decides whether a row may claim
   *  a selection. A string, not the array, so an unrelated edit to a node's
   *  params does not rebuild the tree. */
  canvasNodeIds: string[];
  /** The editor's one selection, and how to move it. */
  selectedId: string | null;
  onSelectStep: (stepId: string) => void;
  /** What the run's root row is called — `#a1b2c3`, the run's short id. */
  runLabel?: string;
  /**
   * A7: this run has reached a terminal state, as the *run record* says — not
   * as its rows imply. The two disagree exactly when the bug this exists for
   * happens: a run killed mid-step leaves that step's row open forever, so
   * rolling "is it finished" up from the rows would ask the stuck row whether
   * it is stuck. See `settleRunningRows`.
   */
  finished?: boolean;
}

export interface RunTreeController {
  root: RunNode | null;
  rows: VisibleRow[];
  /** E1/E2: what this run did to each step of *this* canvas, keyed by canvas
   *  node id — the input `run-graph.ts` turns into tile and edge state. */
  canvasFacts: ReadonlyMap<string, NodeRunFact>;
  loading: boolean;
  failed: boolean;
  /** The row the detail pane is answering about. */
  focused: RunNode | null;
  /** E3: the row this run actually failed at, walking children-first into
   *  sub-flows and loop passes. `null` when the run did not fail — which is
   *  also what keeps the canvas's ⚑ off screen. */
  failure: RunNode | null;
  /** E3: focus the drawer on `failure` and return the canvas step to pan to —
   *  the failure's own tile, or the nearest ancestor that has one. `null` when
   *  there is no failure, or none of its ancestors is on this canvas. */
  revealFailure: () => string | null;
  /** Click/Enter on a row: moves the canvas selection too, when the row has a
   *  canvas node behind it. */
  select: (node: RunNode) => void;
  toggle: (node: RunNode) => void;
  setExpanded: (node: RunNode, expanded: boolean) => void;
  showMore: (node: RunNode) => void;
  errorsOnly: boolean;
  setErrorsOnly: (value: boolean) => void;
  /** One control, because "collapse all" and "expand all" are the same button
   *  in every tree anyone has used. */
  toggleAll: () => void;
  allCollapsed: boolean;
  view: DetailView;
  setView: (view: DetailView) => void;
  context: DetailContext;
}

export function useRunTree({
  runId,
  live,
  canvasNodeIds,
  selectedId,
  onSelectStep,
  runLabel,
  finished,
}: UseRunTreeArgs): RunTreeController {
  const queryClient = useQueryClient();
  const running = live?.status === 'running';

  const steps = useQuery({
    queryKey: ['run-steps', runId],
    queryFn: () => getRunSteps(runId as string),
    enabled: Boolean(runId),
    // A finished run's rows never change again, so the shared cache entry (the
    // per-tile telemetry pills read the same key) is worth reusing; a live run
    // has to be re-read or the tree would show the shape the run had when the
    // drawer opened.
    staleTime: running ? 0 : 5 * 60_000,
    refetchInterval: running ? LIVE_POLL_MS : false,
  });

  // The last poll of a run lands *before* the terminal event, so without this
  // the tree keeps the second-to-last shape until something else invalidates
  // it — the final step's duration and counts missing on the row everyone is
  // looking at, which is the row that just failed.
  const wasRunning = useRef(running);
  useEffect(() => {
    if (wasRunning.current && !running && runId) {
      void queryClient.invalidateQueries({ queryKey: ['run-steps', runId] });
    }
    wasRunning.current = running;
  }, [running, runId, queryClient]);

  const nodeIdsKey = canvasNodeIds.join(ID_SEP);
  const root = useMemo(() => {
    const items = steps.data?.items;
    if (!items) return null;
    const nodes = nodeIdsKey ? nodeIdsKey.split(ID_SEP).map((id) => ({ id })) : [];
    // `nodeIdsKey` rather than the array itself: the ids are all the builder
    // reads, and a string means editing a param does not rebuild the tree.
    return settleRunningRows(buildRunTree(items, { nodes }, { runLabel }), Boolean(finished));
  }, [steps.data, nodeIdsKey, runLabel, finished]);

  const byPath = useMemo(() => {
    const index = new Map<string, RunNode>();
    const walk = (node: RunNode): void => {
      index.set(node.id, node);
      (node.children ?? []).forEach(walk);
    };
    if (root) walk(root);
    return index;
  }, [root]);

  /* Which row each row hangs under. Built alongside `byPath` because two
     questions need it and neither can be answered from a row on its own: which
     tile stands in for a failure buried in a sub-flow (E3), and whether the row
     in focus is already inside the step someone just selected (below).  */
  const parents = useMemo(() => {
    const index = new Map<string, RunNode>();
    const walk = (node: RunNode): void => {
      for (const child of node.children ?? []) {
        index.set(child.id, node);
        walk(child);
      }
    };
    if (root) walk(root);
    return index;
  }, [root]);

  /* E1/E2: the same rows, read as facts about the canvas. Built from
     `run_steps` rather than from the SSE stream, which is what makes a tile
     still know it succeeded after a reload — the stream only exists for a run
     this session started, and before this the canvas went blank-idle the
     moment you refreshed on a finished run.

     The live stream still wins on `status` where it has one: it is ahead of
     the 1.5s poll, and a step going `running` is the transition people watch
     for. It has nothing to say about `ports` (those arrive with the row), so
     the two sources never contradict each other on the same field. */
  const canvasFacts = useMemo(() => {
    const out = new Map<string, NodeRunFact>();
    const walk = (node: RunNode): void => {
      if (node.stepId) out.set(node.stepId, { status: node.status, ports: node.ports });
      (node.children ?? []).forEach(walk);
    };
    if (root) walk(root);
    for (const [id, state] of Object.entries(live?.nodes ?? {})) {
      /* A7, the same rule `settleRunningRows` applies to the tree: once the run
         has ended, the stream's last word about a step may not be `running`. A
         run killed mid-step never gets a `step_complete` for it, so the stream's
         final state for that node is `running` forever — which is how a tile
         went on pulsing under a chip reading "Run failed". Every *other* live
         verdict still wins, including the failure `run_failed` pins to the node
         it blamed, which is the one thing the rows do not carry. */
      if (finished && state.status === 'running') continue;
      const known = out.get(id);
      if (known) out.set(id, { ...known, status: state.status });
      else out.set(id, { status: state.status });
    }
    return out;
  }, [root, live?.nodes, finished]);

  /** The row for a canvas node, if this run has one. Only a top-level row can
   *  answer: `stepId` is set exactly where a row is a step of *this* flow. */
  const rowForStep = useCallback(
    (stepId: string) => {
      for (const node of byPath.values()) if (node.stepId === stepId) return node;
      return undefined;
    },
    [byPath],
  );

  const [overrides, setOverrides] = useState<ExpandOverrides>({});
  const [shownChildren, setShownChildren] = useState<Record<string, number>>({});
  const [errorsOnly, setErrorsOnly] = useState(false);
  const [view, setView] = useState<DetailView>('output');
  const [focusPath, setFocusPath] = useState<string | null>(null);

  const expandTo = useCallback((path: string) => {
    setOverrides((current) => {
      const next = { ...current };
      for (const id of ancestorIds(path)) next[id] = true;
      return next;
    });
  }, []);

  /* The focused row, readable from an effect without making that effect depend
     on it — a dependency here would re-run the follow below every time the
     detail pane moved, which is the loop it exists to break. Same shape as
     `useRunDrawer`'s `latestHeight`. */
  const focusRef = useRef<string | null>(null);
  focusRef.current = focusPath;

  /* A5, the canvas half: selecting a tile highlights and reveals its row. The
     tree never *owns* this — it follows. */
  useEffect(() => {
    if (!selectedId) return;
    const row = rowForStep(selectedId);
    if (!row) return;
    /* Unless the focus is already *inside* that step. A row can be deeper than
       any tile — a step inside a sub-flow, a loop pass — and E3's jump to
       failure lands on exactly such a row while selecting the outermost tile
       that stands for it. Pulling the focus up to that tile's own row would
       throw away the row the jump was about, one render after landing on it. */
    if (isWithin(focusRef.current, row.id, parents)) return;
    setFocusPath(row.id);
    expandTo(row.id);
  }, [selectedId, rowForStep, expandTo, parents]);

  /* Auto-open on the failure: a failed run opens itself to the step that
     actually threw, because the first thing anyone does with a failed run is
     look for it, and a tree that makes them click three times to find what it
     already knows is a tree that has answered nothing. Keyed on the failure's
     path, so it fires once per failure rather than fighting a reader who
     collapses it.

     A9: it *focuses* the row too. Expanding alone only made the failure
     visible — the detail pane went on answering about the run root, so a
     reader who followed "open the step that failed" still had to click the row
     the drawer had just scrolled into view for them. Same two lines
     `revealFailure` uses (`setView('output')` because the pane is now
     answering about a different row), and it stays once-per-failure, so it
     cannot pull the focus back off a row someone chose afterwards. */
  const failure = useMemo(() => (root ? (deepestFailure(root) ?? null) : null), [root]);
  const failurePath = failure?.id;
  const revealedFailure = useRef<string | undefined>(undefined);
  useEffect(() => {
    if (!failurePath || revealedFailure.current === failurePath) return;
    revealedFailure.current = failurePath;
    expandTo(failurePath);
    setFocusPath(failurePath);
    setView('output');
  }, [failurePath, expandTo]);

  /**
   * E3 — jump to the failure, on demand rather than on arrival.
   *
   * The auto-expand above happens once, when the run fails; this is the way
   * back after you have scrolled off, and the canvas's ⚑ button is its only
   * caller so far.
   *
   * It focuses the drawer on the row that *actually* threw — which may be a
   * step inside a sub-flow or a single loop pass, neither of which has a tile —
   * and returns the nearest ancestor that does have one, for the caller to pan
   * to. The two answers are deliberately allowed to differ: the tree can name
   * the real failure and the canvas cannot, so the tree gets it and the canvas
   * gets the closest thing it can honestly select. Returning the id rather than
   * panning here keeps the framing in `FlowCanvas`, where every other pan lives
   * (`jumpToNode`).
   */
  const revealFailure = useCallback((): string | null => {
    if (!failure) return null;
    setFocusPath(failure.id);
    // Same reset `select` does: Input and Logs are questions about the row you
    // were on, and this is a different row.
    setView('output');
    expandTo(failure.id);
    let node: RunNode | undefined = failure;
    while (node && !node.stepId) node = parents.get(node.id);
    return node?.stepId ?? null;
  }, [failure, expandTo, parents]);

  /* A new run starts a new view of it: the previous run's collapsed rows and
     its "show 50 more" belong to rows that no longer exist. The filter and the
     detail view are the reader's own preference and survive. */
  const lastRunId = useRef(runId);
  useEffect(() => {
    if (lastRunId.current === runId) return;
    lastRunId.current = runId;
    setOverrides({});
    setShownChildren({});
    setFocusPath(null);
    revealedFailure.current = undefined;
  }, [runId]);

  const rows = useMemo(
    () => (root ? visibleRows(root, { overrides, errorsOnly, shownChildren }) : []),
    [root, overrides, errorsOnly, shownChildren],
  );

  const focused = useMemo(() => {
    if (focusPath && byPath.has(focusPath)) return byPath.get(focusPath) as RunNode;
    // Nothing chosen yet, or the chosen row went away with the last run: the
    // run root is the honest default — it is the one row that is always there
    // and always has something to say.
    return root;
  }, [focusPath, byPath, root]);

  const select = useCallback(
    (node: RunNode) => {
      setFocusPath(node.id);
      // Switching rows resets to Output. Input and Logs are questions about a
      // *particular* step, and carrying "Logs" onto the next row you click
      // answers a question nobody asked.
      setView('output');
      if (node.stepId) onSelectStep(node.stepId);
    },
    [onSelectStep],
  );

  const setExpandedFor = useCallback((node: RunNode, expanded: boolean) => {
    setOverrides((current) => ({ ...current, [node.id]: expanded }));
  }, []);

  const toggle = useCallback(
    (node: RunNode) => setOverrides((current) => ({ ...current, [node.id]: !isExpanded(node, current) })),
    [],
  );

  const showMore = useCallback((node: RunNode) => {
    setShownChildren((current) => ({
      ...current,
      [node.id]: (current[node.id] ?? CHILD_PAGE) + CHILD_PAGE,
    }));
  }, []);

  const groups = useMemo(() => (root ? groupIds(root) : []), [root]);
  const allCollapsed = useMemo(
    () => groups.length > 0 && groups.every((id) => overrides[id] === false),
    [groups, overrides],
  );
  const toggleAll = useCallback(() => {
    setOverrides(() => {
      const next: ExpandOverrides = {};
      for (const id of groups) next[id] = allCollapsed;
      return next;
    });
  }, [groups, allCollapsed]);

  const context = useMemo<DetailContext>(() => {
    return {
      // The live run's own status when there is one; otherwise the tree's
      // rolled-up root, which is the only evidence a re-opened editor has.
      runStatus: live?.status ?? root?.status ?? 'idle',
      runFinished: live ? live.status !== 'running' : true,
      runDurationMs:
        live && live.endedAt !== null ? live.endedAt - live.startedAt : root?.durationMs,
    };
  }, [live, root]);

  return {
    root,
    rows,
    canvasFacts,
    loading: steps.isLoading,
    failed: steps.isError,
    focused,
    failure,
    revealFailure,
    select,
    toggle,
    setExpanded: setExpandedFor,
    showMore,
    errorsOnly,
    setErrorsOnly,
    toggleAll,
    allCollapsed,
    view,
    setView,
    context,
  };
}

/** Whether `path` is `ancestorId` or sits somewhere beneath it. A walk up the
 *  parent chain rather than a string prefix test: a path is not a reliable
 *  prefix of its descendants once loop passes join the ids, and the tree
 *  already knows who hangs under whom. */
function isWithin(
  path: string | null,
  ancestorId: string,
  parents: ReadonlyMap<string, RunNode>,
): boolean {
  let current = path;
  while (current !== null) {
    if (current === ancestorId) return true;
    current = parents.get(current)?.id ?? null;
  }
  return false;
}
