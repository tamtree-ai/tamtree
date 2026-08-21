/**
 * subflow-edit — applying canvas changes to a child flow's own document.
 *
 * `partitionCanvasChanges` routes a projected node's changes here, keyed by the
 * step whose frame they happened in and stripped back to the child's own node
 * ids. This turns them into a new `FlowDefinition` for that child.
 *
 * **React Flow's reducer does the work.** `applyNodeChanges` already knows what
 * a `position` change means mid-drag versus on drag-stop, what `remove` does,
 * and how `select` interacts with a multi-selection. Reimplementing that here
 * would be a second, subtly different set of semantics for the same events —
 * the child's canvas would drift from the parent's in exactly the ways nobody
 * writes a test for. So the child's steps are lifted into the shape React Flow
 * expects, run through its reducer, and written back.
 *
 * The frame's two offsets (`FRAME_PADDING`, `FRAME_HEADER`) are imported from
 * the projection rather than repeated, because they *are* the frame's
 * coordinate system and a copy that drifts by a pixel moves every step in every
 * child by a pixel per drag.
 *
 * **Coordinates cross a boundary here.** A projected node's position is
 * relative to its frame (React Flow's `extent: 'parent'` contract); the child
 * stores absolute coordinates of its own. `childPositionFor` is the one
 * conversion, and it is the exact inverse of the one `projectSubflow` applies —
 * see the note there about why a drag that saves at an offset is worse than one
 * that fails outright.
 *
 * Pure and React-free (IC5).
 */

import { applyNodeChanges, type Node, type NodeChange } from '@xyflow/react';

import {
  childPositionFor,
  FRAME_HEADER,
  FRAME_PADDING,
  type FrameOrigin,
} from './subflow-projection';
import type { FlowDefinition, NodeInstance } from './types';

/** The minimum React Flow needs to reduce a change: an id and a position. The
 *  child's real node data never comes along, because nothing in the reducer
 *  reads it and copying it would invite someone to start editing it here. */
type PositionalNode = Node<Record<string, unknown>>;

function toRelative(instance: NodeInstance, origin: FrameOrigin): PositionalNode {
  return {
    id: instance.id,
    position: {
      x: instance.position[0] - origin.x + FRAME_PADDING,
      y: instance.position[1] - origin.y + FRAME_HEADER,
    },
    data: {},
  };
}

/**
 * Apply routed changes to `child`, returning a new definition — or the SAME one
 * when nothing the document cares about changed.
 *
 * Returning the same reference matters: it is what stops a pure hover or a
 * measurement echo from marking a child dirty, and what keeps the undo stack's
 * snapshots shallow (`history.ts`).
 */
export function applyChildChanges(
  child: FlowDefinition,
  changes: NodeChange<PositionalNode>[],
  origin: FrameOrigin,
): FlowDefinition {
  const instances = child.nodes ?? [];
  if (instances.length === 0 || changes.length === 0) return child;

  /* Only changes that can alter the stored document. `dimensions` is a
     measurement React Flow made about the DOM and `select` is view state the
     canvas owns — neither is an edit, and treating them as one would mark a
     child dirty for looking at it. */
  const structural = changes.filter(
    (change) => change.type === 'position' || change.type === 'remove' || change.type === 'replace',
  );
  if (structural.length === 0) return child;

  const before = instances.map((instance) => toRelative(instance, origin));
  const after = applyNodeChanges(structural, before);

  const positions = new Map(after.map((node) => [node.id, node.position]));
  let changed = after.length !== instances.length;
  const nodes: NodeInstance[] = [];
  for (const instance of instances) {
    const position = positions.get(instance.id);
    if (!position) {
      changed = true; // removed by the reducer
      continue;
    }
    const [x, y] = childPositionFor(position, origin);
    if (x === instance.position[0] && y === instance.position[1]) {
      nodes.push(instance);
      continue;
    }
    changed = true;
    nodes.push({ ...instance, position: [x, y] });
  }
  if (!changed) return child;

  const remaining = new Set(nodes.map((instance) => instance.id));
  return {
    ...child,
    nodes,
    /* A removed step takes its wiring with it. Left behind, a connection naming
       a node that is gone saves cleanly and fails at run time with "unknown
       node" — the same failure the parent's rename path is written to avoid. */
    connections: (child.connections ?? []).filter(
      (connection) => remaining.has(connection.from_node) && remaining.has(connection.to_node),
    ),
    nodes_in_order: (child.nodes_in_order ?? []).filter((id) => remaining.has(id)),
  };
}
