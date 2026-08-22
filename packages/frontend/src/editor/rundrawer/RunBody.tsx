/**
 * The drawer's body: **tree on the left, one answer on the right.**
 *
 * Two regions, not three. The old surface had a strip of ports, a JSON blob and
 * a canvas selection that all described the same run from different angles and
 * none of which agreed; this is one list of what happened and one pane saying
 * what the chosen row did. Everything else in this file is the plumbing that
 * keeps those two regions in step — which is why the state lives one level up,
 * in `useRunTree`, and this component is given it.
 */

import { useState } from 'react';

import { cn } from '../../lib/utils';
import type { Connection, PinnedItem } from '../types';
import type { RunEventOut } from '../../lib/flows';
import { RunDetail } from '../../components/runs/runtree/RunDetail';
import { RunTimeline } from '../../components/runs/RunTimeline';
import { RunTree } from '../../components/runs/runtree/RunTree';
import { parsePath, type RunNode } from '../../components/runs/runtree/run-tree';
import type { RunTreeController } from './useRunTree';

/** The tree's docked width. Wide enough for a four-deep row with its label and
 *  duration intact, narrow enough that the answer beside it is the larger
 *  thing — the tree is how you choose, not what you read. */
const TREE_W = 366;

export interface RunBodyProps {
  runId: string | null;
  tree: RunTreeController;
  connections: readonly Connection[];
  /** Expanded mode: the tree takes a share rather than a fixed width, and
   *  prints A6's extra columns in the room that frees. */
  expanded?: boolean;
  onOpenSubflow?: (stepId: string, childNodeId: string) => void;
  /**
   * A3: the parked-run banner, above the split. A slot rather than the banner
   * itself because the drawer does not fetch — everything it shows is handed
   * to it — and because it is rendered whatever state the tree is in: a run
   * asking for a decision must not be hidden behind "Loading this run…".
   */
  approval?: React.ReactNode;
  /**
   * Bucket 4: the run-level failure verdict, in the same place and for the same
   * reason as `approval`. A slot, not the banner, because the drawer does not
   * fetch — and rendered outside the tree's own states because *"couldn't load
   * this run's steps"* is exactly the case where the run record's own verdict is
   * the only thing left that can explain anything.
   *
   * A second slot rather than one shared `banner`, though the two states are
   * mutually exclusive today (a run is parked or it is failed, never both):
   * the exclusivity is the *run model's*, not this component's, and encoding it
   * here as a single slot would make a future third banner a rewrite. `framed`
   * stacks whatever it is given.
   */
  failure?: React.ReactNode;
  /**
   * B4 — **Run details**, the §4.8 fold: cost, checks, version, trigger, timing
   * and the vendor trace links. A slot, for the same reason `approval` and
   * `failure` are slots: the drawer does not fetch, and the fold's trace links
   * are the one thing in this bucket that needs a request.
   *
   * **Given only in expanded mode**, which is why there is no `expanded` test
   * around it here. The caller owns that decision because the caller also owns
   * the query behind it — gating the render in one place and the fetch in
   * another is how a docked drawer comes to pay for a surface it never draws.
   *
   * Rendered *below* whichever body applies, including the failed and empty
   * ones, on Bucket 4's argument: "couldn't load this run's steps" is exactly
   * the case where the run record's own facts are the only thing left that can
   * explain anything.
   */
  details?: React.ReactNode;
  /** §2.4: the run's event log, for the pane's `What the agent did` view.
   *  Passed straight through — see `RunDetail.traceEvents`. */
  traceEvents?: readonly RunEventOut[];
  traceLoading?: boolean;
  /** P3.4 pinning, passed through to the detail pane. */
  isPinned?: (stepId: string) => boolean;
  onPin?: (stepId: string, items: PinnedItem[]) => void;
  onUnpin?: (stepId: string) => void;
}

export function RunBody({
  runId,
  tree,
  connections,
  expanded,
  approval,
  failure,
  details,
  traceEvents,
  traceLoading,
  onOpenSubflow,
  isPinned,
  onPin,
  onUnpin,
}: RunBodyProps) {
  /* The banner sits above whichever of the four bodies below applies, so it is
     wrapped around them rather than placed inside the split. */
  /**
   * §2.8 — **Steps or Timing**, over the left column, in expanded mode only.
   *
   * The tree is ordered and indented by *structure*, which is what makes it the
   * right way to find a step and the wrong way to answer two questions: what
   * ran at the same time, and where the gaps are. A run whose wall clock is 40 s
   * of which 38 were spent parked on an approval reads, in the tree, as a set of
   * fast steps and an unexplained total.
   *
   * D-B1 put it here rather than in the detail pane: a timeline is a **run**
   * fact — every step on one axis, belonging to no single row — where the pane
   * answers about the row you picked. Replacing the tree rather than sitting
   * above it keeps the split at two regions, and the pane goes on answering
   * while the left side changes what it is showing.
   *
   * Expanded only, and **not remembered** — `drawer-layout.ts`'s rule for
   * expanded itself, for the same reason: it is a thing you switch to in order
   * to look at something, and a drawer that opened on a timeline tomorrow
   * because you looked at one today would be memory that is worse than none.
   * Nothing resets it on the way out; `expanded` simply stops being true, and
   * the tree is what a docked drawer draws.
   */
  const [timing, setTiming] = useState(false);
  const showsTiming = Boolean(expanded) && timing;

  const banners = approval || failure;
  const framed = (body: React.ReactNode) =>
    banners || details ? (
      <div className="flex h-full min-h-0 flex-col">
        {/* `max-h` + `overflow-auto`: a failure banner carrying an unfolded
            traceback can outgrow the drawer, and a banner that pushes the tree
            off the bottom answers "whose fault" by hiding "where".

            50%, from measuring rather than taste. The docked drawer opens at
            270px (`DRAWER_DEFAULT_PX`), which is 229px of body; a dense failure
            banner at its fullest — verdict, lead, blast radius, ref and code —
            measures ~98px, and 8px of strip padding above and below puts it at
            ~114px. The cap is set just clear of that, so it **binds only once
            the reader unfolds the traceback** and never clips a banner that is
            merely doing its job. A first pass at 45% clipped exactly that
            banner and made it scroll to read, which is worse than either. */}
        {banners && (
          <div className="max-h-[50%] shrink-0 space-y-2 overflow-auto border-b border-line p-2">
            {approval}
            {failure}
          </div>
        )}
        <div className="min-h-0 flex-1">{body}</div>
        {details && (
          /* `max-h` + `overflow-auto` for the same reason the banner strip has
             them, and a smaller share: this is the run's *record*, consulted
             after the answer, and it must never be able to push the tree it
             sits under off the bottom.

             `@container/detail` is not decoration — it is the fold's layout
             contract, and the browser is the only thing that could have caught
             its absence. `RunDetailsFold`'s grid asks `@[520px]/detail` and
             `@[860px]/detail` how much room it has; on `/runs/:id` that
             question is answered by `DETAIL_PAGE_WRAPPER`, and in here nothing
             was answering it at all. An unmatched container query does not
             error — it simply never fires, so the fold rendered its six tiles
             one per row, three times taller than it should be and scrolling
             inside a strip built to hold it. Declaring the container here is
             the drawer taking on the same obligation the page already had.

             45%, from measuring rather than taste, and the same lesson Bucket 4
             learned in the other direction. On a 1440x900 window the drawer's
             frame is 862px and the fold at three columns is 379px of content —
             44% — so a cap set below that would clip a fold that is merely
             doing its job and make it *scroll to read*, which is worse than the
             crowding a cap exists to prevent. It now sits just clear, so it
             binds only on a short window or a run with more record than usual
             (several models, a list of trace links) — and it still guarantees
             the thing that matters: the record is never the larger half. */
          <div className="@container/detail max-h-[45%] shrink-0 overflow-auto border-t border-line p-2">
            {details}
          </div>
        )}
      </div>
    ) : (
      body
    );

  if (tree.loading && !tree.root) {
    return framed(<p className="px-3 py-2 text-sm text-ink-3">Loading this run…</p>);
  }
  if (tree.failed) {
    return framed(
      <p className="px-3 py-2 text-sm text-danger-ink">
        Couldn’t load this run’s steps. The run itself is unaffected.
      </p>,
    );
  }
  if (!tree.root || !tree.focused) {
    return framed(
      <p className="px-3 py-2 text-sm text-ink-3">
        No steps have been recorded for this run yet.
      </p>,
    );
  }

  return framed(
    <div className="flex h-full min-h-0">
      <div
        className={cn('flex min-h-0 shrink-0 flex-col border-r border-line bg-surface')}
        style={{ width: expanded ? '56%' : TREE_W }}
      >
        {expanded && (
          /* One 26px strip, and only in the mode that has the room for it. The
             labels are the run's two questions rather than the two components'
             names: `Steps` is what happened, `Timing` is where the time went. */
          <div
            className="flex shrink-0 items-center gap-1 border-b border-line px-2 py-1"
            role="group"
            aria-label="Left view"
          >
            {([false, true] as const).map((candidate) => (
              <button
                key={String(candidate)}
                type="button"
                aria-pressed={timing === candidate}
                onClick={() => setTiming(candidate)}
                className={cn(
                  'rounded-btn px-2 py-0.5 text-xs font-bold',
                  timing === candidate
                    ? 'bg-surface-2 text-ink'
                    : 'text-ink-3 hover:bg-surface-2 hover:text-ink-2',
                )}
              >
                {candidate ? 'Timing' : 'Steps'}
              </button>
            ))}
            <span className="ml-2 truncate text-xs text-ink-3">
              {timing ? 'Each bar is one step, to scale.' : 'What happened, in order.'}
            </span>
          </div>
        )}
        {showsTiming ? (
          <div className="min-h-0 flex-1 overflow-auto">
            <RunTimeline
              /* The rows the tree was built from, which `useRunTree` now
                 exposes for exactly the three shared readers typed over
                 `StepOut`. Rebuilding the bar geometry over `RunNode` would
                 fork arithmetic that is already tested (`timelineRows`) — a
                 second copy of a calculation is a second thing to get wrong. */
              steps={[...tree.steps]}
              label={timelineLabel}
              selectedNodeId={tree.focused.path || null}
              onSelect={(nodeId) => {
                const found = findByPath(tree.root, nodeId);
                if (found) tree.select(found);
              }}
            />
          </div>
        ) : (
          <RunTree
            rows={tree.rows}
            focusedId={tree.focused.id}
            onSelect={tree.select}
            onToggle={tree.toggle}
            onSetExpanded={tree.setExpanded}
            onShowMore={tree.showMore}
            errorsOnly={tree.errorsOnly}
            onErrorsOnlyChange={tree.setErrorsOnly}
            onToggleAll={tree.toggleAll}
            allCollapsed={tree.allCollapsed}
            runFinished={tree.context.runFinished}
            waitingStepId={tree.context.waitingStepId}
            runStatus={tree.context.runStatus}
            wide={expanded}
          />
        )}
      </div>
      <div className="min-h-0 min-w-0 flex-1">
        <RunDetail
          runId={runId}
          node={tree.focused}
          context={tree.context}
          view={tree.view}
          onViewChange={tree.setView}
          connections={connections}
          traceEvents={traceEvents}
          traceLoading={traceLoading}
          onOpenSubflow={onOpenSubflow}
          isPinned={isPinned}
          onPin={onPin}
          onUnpin={onUnpin}
        />
      </div>
    </div>,
  );
}

/**
 * A bar's label: the step's **own** id, not its path — plus the loop pass it
 * belongs to, where it belongs to one.
 *
 * A step inside a sub-flow is `format`, the same word its row in the tree
 * carries: a bar labelled `enrich.format` beside a row labelled `format` would
 * read as two different steps.
 *
 * **The pass is not optional here, and the browser is why.** The tree tells
 * four passes apart by nesting them under `Pass 1`…`Pass 4`; a timeline is one
 * flat axis with no nesting to do that, so on a nine-bar run of a four-pass
 * loop it drew four bars labelled `start` and three labelled `revise` and left
 * the reader no way to say which pass was the slow one — which is the single
 * question a loop's timeline exists to answer.
 *
 * **From the path, not from `iteration`.** S1 put the pass on the row so that
 * "grouping iterations should not need a parser" — but the field reads `null`
 * on every row of a real four-pass run in the dev database, including rows
 * whose `node_id` is plainly `revisions:0.start`. The path is what the tree
 * itself parses and what the engine is *obliged* to get right, because the
 * whole run's nesting is encoded in it. `iteration` is taken when it is there
 * and never depended on.
 *
 * The pass comes from the nearest enclosing segment that carries one: for
 * `revisions:0.start` the pass is on `revisions`, not on `start`.
 *
 * (`/runs/:id`'s own timeline has the same ambiguity. It is not fixed here:
 * that page's `stepLabel` also feeds its screen-reader announcer, so the change
 * is a wider one than this bucket's.)
 */
function timelineLabel(step: {
  node_id: string | null;
  node_type: string;
  iteration?: number | null;
}): string {
  if (!step.node_id) return step.node_type;
  const segments = parsePath(step.node_id);
  const own = segments.at(-1)?.nodeId ?? step.node_id;
  const fromPath = segments.filter((segment) => segment.iteration !== undefined).at(-1)?.iteration;
  const pass = fromPath ?? step.iteration ?? undefined;
  // One-based, as `Pass N` is everywhere else a person reads it.
  return pass === undefined || pass === null ? own : `${own} · pass ${pass + 1}`;
}

/**
 * The tree row a bar stands for, by qualified node id.
 *
 * A walk of the whole tree, not of `tree.rows`: the visible rows are what the
 * reader has expanded, and a timeline draws every step the run recorded —
 * including the ones inside a collapsed loop. Selecting one of those is exactly
 * the case the timeline exists for (*where did the 38 seconds go*), and
 * matching against the visible rows would silently do nothing there.
 */
function findByPath(node: RunNode | null, path: string): RunNode | null {
  if (!node) return null;
  if (node.path === path) return node;
  for (const child of node.children ?? []) {
    const found = findByPath(child, path);
    if (found) return found;
  }
  return null;
}
