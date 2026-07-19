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
 * nodes, so React Flow sees known dimensions and renders them. Every other
 * synthetic change is dropped: routing it into `useNodesState` would be a no-op
 * (the node isn't there) and position/selection are owned elsewhere.
 *
 * Pure and React-free (IC5) so the partition/merge logic is unit-tested without
 * mounting React Flow (which jsdom can't measure anyway — U27).
 */

import type { Dimensions, Node, NodeChange } from '@xyflow/react';

import { isSyntheticMemberId } from './members-projection';

/** Measured dimensions of synthetic member nodes, keyed by their synthetic id. */
export type MemberDims = Record<string, Dimensions>;

/**
 * Split raw React Flow node changes into the ones that belong to real (persisted)
 * nodes and the measured dimensions of synthetic member nodes. `realChanges` is
 * forwarded to `useNodesState`'s `onNodesChange`; `memberDims` is merged into the
 * side map (see `mergeMemberDims`) and fed back as `measured`.
 */
export function partitionMemberChanges<NodeType extends Node>(
  changes: NodeChange<NodeType>[],
): { realChanges: NodeChange<NodeType>[]; memberDims: MemberDims } {
  const realChanges: NodeChange<NodeType>[] = [];
  const memberDims: MemberDims = {};
  for (const change of changes) {
    const id = 'id' in change ? change.id : undefined;
    if (id && isSyntheticMemberId(id)) {
      if (change.type === 'dimensions' && change.dimensions) {
        memberDims[id] = change.dimensions;
      }
      continue;
    }
    realChanges.push(change);
  }
  return { realChanges, memberDims };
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
