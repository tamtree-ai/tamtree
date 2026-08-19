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
 * This is the page's assembly of the same two components the drawer's `RunBody`
 * assembles. They are deliberately separate files: what differs is not the model
 * but the frame — a 300px dock beside a canvas and a 1280px page column want
 * different heights, different chrome and different empty states, and one
 * component with an `isPage` flag would be both of them badly.
 */

import { Maximize2, Minimize2 } from 'lucide-react';
import { useState } from 'react';

import { Button } from '../../ui';
import type { Connection } from '../../../editor/types';
import type { RunTreeController } from '../../../editor/rundrawer/useRunTree';
import { RunDetail } from './RunDetail';
import type { ManifestLookup } from './RunNodeTile';
import { RunTree } from './RunTree';

/** The tree's share of the split. Wider than the drawer's fixed 366px because a
 *  page column has the room, and the tree is where a long run is navigated. */
const TREE_SHARE = '38%';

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
  manifestOf,
  onReveal,
}: RunWorkspaceProps) {
  const [expanded, setExpanded] = useState(false);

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
    <div className="flex h-full min-h-0">
      <div
        className="flex min-h-0 shrink-0 flex-col border-r border-line bg-surface"
        style={{ width: TREE_SHARE }}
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
      <div className="min-h-0 min-w-0 flex-1">
        <RunDetail
          runId={runId}
          node={tree.focused}
          context={tree.context}
          view={tree.view}
          onViewChange={tree.setView}
          connections={connections}
          /* §4.7: the page's pane wears the inspector's header — the tile, the
             name, the id and the walk through this row's siblings. The tree is
             what the walk walks, so the pane needs it. */
          root={tree.root}
          onSelect={tree.select}
          manifestOf={manifestOf}
          onReveal={onReveal}
          slot={detailSlot}
        />
      </div>
    </div>,
  );
}
