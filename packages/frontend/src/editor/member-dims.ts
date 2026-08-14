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
 */

import type { Dimensions, Node, NodeChange } from '@xyflow/react';

import { isProjectedId } from './projection-ids';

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
 * `memberSelection` drives the canvas's `selectedId`.
 *
 * Only the LAST selection change is returned. React Flow emits one per node when
 * a click moves the selection (`select:false` on the old, `select:true` on the
 * new), and in that batch the newly clicked node is what the user meant.
 */
/* Sub-workflow children (T2.7) travel this channel too: they are projected the
   same way, hit the same CP-CC2 visibility trap, and have no stored layout, so
   their position changes are dropped for the same reason members' are. The
   name still says "member" because that is what it was built for and renaming
   it would touch more than it explains. */
export function partitionMemberChanges<NodeType extends Node>(
  changes: NodeChange<NodeType>[],
): {
  realChanges: NodeChange<NodeType>[];
  memberDims: MemberDims;
  memberSelection: MemberSelection | null;
} {
  const realChanges: NodeChange<NodeType>[] = [];
  const memberDims: MemberDims = {};
  let memberSelection: MemberSelection | null = null;
  for (const change of changes) {
    const id = 'id' in change ? change.id : undefined;
    if (id && isProjectedId(id)) {
      if (change.type === 'dimensions' && change.dimensions) {
        memberDims[id] = change.dimensions;
      } else if (change.type === 'select') {
        memberSelection = { id, selected: change.selected };
      }
      continue;
    }
    realChanges.push(change);
  }
  return { realChanges, memberDims, memberSelection };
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
