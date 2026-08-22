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

import { cn } from '../../lib/utils';
import type { Connection, PinnedItem } from '../types';
import type { RunEventOut } from '../../lib/flows';
import { RunDetail } from '../../components/runs/runtree/RunDetail';
import { RunTree } from '../../components/runs/runtree/RunTree';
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
