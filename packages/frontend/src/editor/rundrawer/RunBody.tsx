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
  onOpenSubflow,
  isPinned,
  onPin,
  onUnpin,
}: RunBodyProps) {
  /* The banner sits above whichever of the four bodies below applies, so it is
     wrapped around them rather than placed inside the split. */
  const framed = (body: React.ReactNode) =>
    approval ? (
      <div className="flex h-full min-h-0 flex-col">
        <div className="shrink-0 border-b border-line p-2">{approval}</div>
        <div className="min-h-0 flex-1">{body}</div>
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
          onOpenSubflow={onOpenSubflow}
          isPinned={isPinned}
          onPin={onPin}
          onUnpin={onUnpin}
        />
      </div>
    </div>,
  );
}
