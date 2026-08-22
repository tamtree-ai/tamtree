/**
 * V2 — the run, as one panel that does not move: **tree left, one answer right.**
 *
 * The page this replaces stacked a flat list of steps above a detail card in a
 * two-column media grid. Two things were wrong with it, and only one was
 * cosmetic. The flat list did not so much hide a run's nesting as lie about it
 * (`03-run-detail-uplift.md` §2c) — but worse, picking a step re-laid the page
 * out under the reader: the card on the right grew or shrank with whatever the
 * step had produced, so choosing step 4 to read it could push step 4 off screen.
 *
 * So the panel has a **fixed height** and each pane scrolls inside it. Selecting
 * a step changes the right-hand pane and nothing else — the page's own scroll
 * offset is unchanged, which `RunDetailPage.test.tsx` asserts rather than
 * assumes. `clamp()` is what keeps that honest across viewports: tall enough to
 * be a workspace on a laptop, capped so it does not become the whole page on a
 * monitor.
 *
 * **Expand** is the escape hatch for the long run. Forty steps in a 740px panel
 * is a keyhole, and the answer is more height rather than letting the panel grow
 * without limit — an unbounded panel is the stacked layout again with extra
 * steps.
 *
 * **Narrow, it drills down** (§4.10, `workspace-layout.ts`). Below 640px of
 * *this container* the split stops fitting, so the panes take turns: the tree
 * fills the width, picking a step slides the detail in over it, and a back
 * arrow returns. The prototype lets both panes flow into the page at that width
 * and this deliberately does not — the tree manages its own scroller (focus is
 * taken with `preventScroll` and the row is revealed inside that one element,
 * which is what keeps V2's promise that picking a step never moves the page),
 * and a pane with `overflow: visible` has no scroller to reveal into. So the
 * panel stays a panel and the visible pane takes all of it, which at these
 * widths is most of the window anyway.
 *
 * This is the page's assembly of the same two components the drawer's `RunBody`
 * assembles. They are deliberately separate files: what differs is not the model
 * but the frame — a 300px dock beside a canvas and a 1280px page column want
 * different heights, different chrome and different empty states, and one
 * component with an `isPage` flag would be both of them badly.
 */

import { Maximize2, Minimize2 } from 'lucide-react';
import { useCallback, useState } from 'react';

import { Button } from '../../ui';
import type { Connection } from '../../../editor/types';
import type { RunTreeController } from '../../../editor/rundrawer/useRunTree';
import { RunDetail } from './RunDetail';
import type { ManifestLookup } from './RunNodeTile';
import { RunTree } from './RunTree';
import type { RunNode } from './run-tree';
import {
  WORKSPACE_DETAIL_PANE,
  WORKSPACE_DETAIL_SHOWN,
  WORKSPACE_DETAIL_STOWED,
  WORKSPACE_DRILLDOWN_ONLY,
  WORKSPACE_SPLIT,
  WORKSPACE_TREE_PANE,
  WORKSPACE_TREE_SHOWN,
  WORKSPACE_TREE_STOWED,
} from './workspace-layout';
import { cn } from '../../../lib/utils';
import type { RunEventOut } from '../../../lib/flows';

/** Resting height, and the expanded one. Both are `clamp`ed rather than fixed:
 *  `100vh - 360px` is the room left once the shell bar, the hero, the tiles and
 *  the page's own padding have taken theirs. */
const RESTING_H = 'clamp(430px, calc(100vh - 360px), 740px)';
const EXPANDED_H = 'calc(100vh - 150px)';

export interface RunWorkspaceProps {
  runId: string;
  tree: RunTreeController;
  /** This flow's wiring, for naming where a step's input came from. Empty on a
   *  page that has not fetched the executed definition — the pane degrades to
   *  not naming sources, which is honest, rather than naming the wrong ones. */
  connections?: readonly Connection[];
  /** Page-only content for the bottom of the detail pane — see `RunDetail.slot`. */
  detailSlot?: React.ReactNode;
  /** §2.4: the run's event log, for the pane's `What the agent did` view.
   *  Passed straight through — see `RunDetail.traceEvents` for why it is the
   *  whole list rather than one row's slice. */
  traceEvents?: readonly RunEventOut[];
  traceLoading?: boolean;
  /** §4.7: how to tint a step's tile — the page's `/api/node-types` map, as a
   *  lookup. Absent, the header's tile keeps the glyph and drops the colour. */
  manifestOf?: ManifestLookup;
  /** §5: the footer's **See this step in the workflow**, given the workflow
   *  node the selected row ran. */
  onReveal?: (nodeId: string) => void;
}

export function RunWorkspace({
  runId,
  tree,
  connections = [],
  detailSlot,
  traceEvents,
  traceLoading,
  manifestOf,
  onReveal,
}: RunWorkspaceProps) {
  const [expanded, setExpanded] = useState(false);
  /*
   * §4.10: which pane the drill-down is showing. Ignored above the threshold —
   * the classes there show both panes whatever this says, so a reader who
   * narrows the window mid-read finds the step they had open rather than a list
   * they have to find it in again.
   */
  const [pane, setPane] = useState<'list' | 'detail'>('list');

  /* Picking a step is what drills in. Wrapped here rather than in the tree,
     because the tree does not know it is half of a split — the drawer mounts
     the same component with no second pane to reveal. */
  const selectAndDrillIn = useCallback(
    (node: RunNode) => {
      tree.select(node);
      setPane('detail');
    },
    [tree],
  );

  /* Every state renders the same frame. A panel that collapses to a sentence
     while it loads and springs back to 600px when it arrives is the reflow this
     component exists to remove, just moved to a different moment. */
  const frame = (body: React.ReactNode) => (
    <section
      aria-label="What happened, step by step"
      className="mt-6 flex flex-col overflow-hidden rounded border border-line bg-surface"
      style={{ height: expanded ? EXPANDED_H : RESTING_H }}
    >
      <div className="flex shrink-0 items-center gap-3 border-b border-line px-4 py-2.5">
        <h2 className="text-sm font-[650] text-ink">What happened, step by step</h2>
        <p className="truncate text-sm text-ink-3">Pick a step to see what it received and produced.</p>
        <Button
          variant="ghost"
          size="sm"
          className="ml-auto shrink-0"
          aria-expanded={expanded}
          onClick={() => setExpanded((open) => !open)}
          icon={
            expanded ? (
              <Minimize2 className="h-4 w-4" aria-hidden />
            ) : (
              <Maximize2 className="h-4 w-4" aria-hidden />
            )
          }
        >
          {expanded ? 'Shrink' : 'Expand'}
        </Button>
      </div>
      <div className="min-h-0 flex-1">{body}</div>
    </section>
  );

  if (tree.loading && !tree.root) {
    return frame(<p className="px-4 py-3 text-sm text-ink-3">Loading this run…</p>);
  }
  if (tree.failed) {
    return frame(
      <p className="px-4 py-3 text-sm text-danger-ink">
        Couldn’t load this run’s steps. The run itself is unaffected.
      </p>,
    );
  }
  if (!tree.root || !tree.focused) {
    return frame(
      <p className="px-4 py-3 text-sm text-ink-3">No steps have been recorded for this run yet.</p>,
    );
  }

  return frame(
    <div className={WORKSPACE_SPLIT}>
      <div
        data-pane="tree"
        className={cn(
          WORKSPACE_TREE_PANE,
          pane === 'detail' ? WORKSPACE_TREE_STOWED : WORKSPACE_TREE_SHOWN,
        )}
      >
        <RunTree
          rows={tree.rows}
          focusedId={tree.focused.id}
          onSelect={selectAndDrillIn}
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
          /* §4.3: the page has the width for a second line and no canvas
             printing the names anywhere else. The drawer has neither. */
          subtitles
          /* §4.9: and the width for a search box, on the surface where a long
             run is actually read end to end. */
          searchable
          query={tree.query}
          onQueryChange={tree.setQuery}
        />
      </div>
      <div
        data-pane="detail"
        className={cn(
          WORKSPACE_DETAIL_PANE,
          pane === 'list' ? WORKSPACE_DETAIL_STOWED : WORKSPACE_DETAIL_SHOWN,
        )}
      >
        <RunDetail
          runId={runId}
          node={tree.focused}
          context={tree.context}
          view={tree.view}
          onViewChange={tree.setView}
          connections={connections}
          traceEvents={traceEvents}
          traceLoading={traceLoading}
          /* §4.7: the page's pane wears the inspector's header — the tile, the
             name, the id and the walk through this row's siblings. The tree is
             what the walk walks, so the pane needs it. */
          root={tree.root}
          onSelect={tree.select}
          /* §4.10: the way back to the list, drawn only where the list is gone.
             The pane's own prev/next walk keeps calling `tree.select` above —
             it moves within the detail, so it must not drill anywhere. */
          onBack={() => setPane('list')}
          backClassName={WORKSPACE_DRILLDOWN_ONLY}
          manifestOf={manifestOf}
          onReveal={onReveal}
          slot={detailSlot}
        />
      </div>
    </div>,
  );
}
