/**
 * member-dims — the measured-dimension side-channel for synthetic crew-member
 * nodes (the CP-CC2 visibility fix).
 *
 * Synthetic member nodes are merged into the React Flow display graph only, never
 * into the `useNodesState` store (IC1). React Flow v12 hides a node until it has
 * dimensions (`nodeHasDimensions`), and it only *preserves* an internal node's
 * measured dimensions across renders when the incoming node object is the SAME
 * reference (`adoptUserNodes` checkEquality branch). Our member nodes are
 * re-projected as fresh objects every render with no `measured`, so React Flow
 * would lose their dimensions every render and leave them `visibility:hidden`
 * forever — the confirmed 2026-07-19 defect.
 *
 * The ResizeObserver still fires for these nodes (they're in the prop / node
 * lookup), emitting a `dimensions` NodeChange through `onNodesChange`. We divert
 * those into a small side map and re-attach them as `measured` on the projected
 * nodes, so React Flow sees known dimensions and renders them.
 *
 * Selection travels the same way, and for the same reason. A member node's
 * `selected` flag is stamped by the canvas from its own `selectedId` state, and
 * `selectedId` used to be set only by `onSelectionChange` — which React Flow
 * fires from its store, which for a controlled graph only learns about selection
 * from the flag we stamp. That circle meant a member node could never become
 * selected: clicking it emitted a `select` change that was dropped, so the flag
 * stayed false, so nothing ever fired (confirmed in a real browser, 2026-07-20 —
 * jsdom cannot click a React Flow node, U27). Diverting the `select` change
 * breaks the circle. Position changes are still dropped: members have no stored
 * layout (their positions are derived from the lead's).
 *
 * Pure and React-free (IC5) so the partition/merge logic is unit-tested without
 * mounting React Flow (which jsdom can't measure anyway — U27).
 *
 * The partition outgrew the file's name when sub-workflow children became
 * editable — see `partitionCanvasChanges`. The module keeps the name because
 * the dimension side-channel above is still exactly what it says it is.
 */

import type { Dimensions, Node, NodeChange } from '@xyflow/react';

import { isProjectedId } from './projection-ids';
import { parseSubflowNodeId } from './subflow-projection';

/** Measured dimensions of synthetic member nodes, keyed by their synthetic id. */
export type MemberDims = Record<string, Dimensions>;

/** A member node being selected or deselected by React Flow. */
export interface MemberSelection {
  id: string;
  selected: boolean;
}

/**
 * Split raw React Flow node changes into the ones that belong to real (persisted)
 * nodes and the parts of a synthetic member node's state the canvas owns itself.
 * `realChanges` is forwarded to `useNodesState`'s `onNodesChange`; `memberDims`
 * is merged into the side map (see `mergeMemberDims`) and fed back as `measured`;
 * `projectedSelection` drives the canvas's `selectedId` and `selectedIds`.
 *
 * **Every** selection change in the batch is returned, in order. This used to
 * keep only the last, on the reasoning that React Flow emits one per node when a
 * click moves the selection (`select:false` on the old, `select:true` on the
 * new) and the newly clicked node is what the user meant. That is true of a crew
 * member, which is single-select — and wrong of a sub-workflow's steps, which
 * are not. Dropping the `select:false` half of the batch left the old node in
 * `selectedIds`, and because a projected node's `selected` flag is *stamped from
 * `selectedIds`* the canvas then re-reported it as selected on the next render.
 * The selection could be added to and never taken from, so clicking through a
 * child's steps piled them all up and clicking the empty pane cleared none of
 * them. The caller folds the whole batch instead.
 */
/**
 * Sub-workflow children (T2.7) travel this channel too: they are projected the
 * same way and hit the same CP-CC2 visibility trap. What changes with D1 is
 * what happens to the *rest* of their changes.
 *
 * Everything that was not a dimension or a selection used to be dropped on the
 * floor here, because a projected node had no document to write to. A child's
 * steps are now editable in place, so a `sub:` change is **routed** rather than
 * swallowed: it comes back out under `subflowChanges`, keyed by the step whose
 * frame it happened in and stripped back to the child's own node id, ready to
 * apply against that child's own node array.
 *
 * `member:` and `delegate:` ids keep today's behaviour exactly — a crew member
 * still has no stored layout of its own (its position is derived from the
 * lead's), so its position changes are still dropped, and the crew projection
 * is untouched by any of this.
 *
 * The name changed with the job. It has not been member-specific since the
 * sub-workflow projection landed, and a second projection routing through
 * something called `partitionMemberChanges` is how the next person misses it.
 */
export function partitionCanvasChanges<NodeType extends Node>(
  changes: NodeChange<NodeType>[],
): {
  realChanges: NodeChange<NodeType>[];
  memberDims: MemberDims;
  /** Every select/deselect on a projected node in this batch, in the order
   *  React Flow emitted them. Folded — not replaced — into the canvas's
   *  selection, which is the only way a deselect can survive the trip. */
  projectedSelection: MemberSelection[];
  /** Changes bound for an open child's own document, keyed by the parent step
   *  whose frame they happened in, de-prefixed to the child's node ids. */
  subflowChanges: Map<string, NodeChange<NodeType>[]>;
} {
  const realChanges: NodeChange<NodeType>[] = [];
  const memberDims: MemberDims = {};
  const projectedSelection: MemberSelection[] = [];
  const subflowChanges = new Map<string, NodeChange<NodeType>[]>();
  for (const change of changes) {
    const id = 'id' in change ? change.id : undefined;
    if (id && isProjectedId(id)) {
      if (change.type === 'dimensions' && change.dimensions) {
        memberDims[id] = change.dimensions;
      } else if (change.type === 'select') {
        projectedSelection.push({ id, selected: change.selected });
      }
      /* Dimensions and selection are *also* routed on, not instead: the side
         map keeps the node visible and the canvas owns the selection, while the
         child's document needs the same select to keep its own node flags in
         step. Only a `sub:` id has a document to route to. */
      const projected = parseSubflowNodeId(id);
      if (projected) {
        const forStep = subflowChanges.get(projected.stepId) ?? [];
        forStep.push({ ...change, id: projected.childNodeId } as NodeChange<NodeType>);
        subflowChanges.set(projected.stepId, forStep);
      }
      continue;
    }
    realChanges.push(change);
  }
  return { realChanges, memberDims, projectedSelection, subflowChanges };
}

/**
 * Merge freshly measured member dimensions into the running map, returning the
 * SAME reference when nothing changed. Referential stability matters: this map
 * feeds `measured` back onto the nodes, and a needless new object would re-render
 * the canvas (and, since React Flow keeps observing these nodes, risk a measure
 * feedback loop). Ids no longer present are left untouched — they cost nothing
 * and a member's id is stable while its index holds; stale entries are harmless.
 */
export function mergeMemberDims(prev: MemberDims, incoming: MemberDims): MemberDims {
  let changed = false;
  const next: MemberDims = { ...prev };
  for (const [id, dim] of Object.entries(incoming)) {
    const existing = prev[id];
    if (!existing || existing.width !== dim.width || existing.height !== dim.height) {
      next[id] = dim;
      changed = true;
    }
  }
  return changed ? next : prev;
}
