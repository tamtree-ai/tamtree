/**
 * subflow-projection — a child flow's real steps, drawn inside its parent's
 * canvas (workflow-v3 phase 2, T2.7).
 *
 * The second projection in this editor, after `members-projection.ts`, and it
 * follows the same law: **projected nodes exist in the React Flow display
 * graph only and never in `definition.nodes`** (IC1). `graphToFlow` strips
 * them by id prefix regardless of how the canvas wires the merge, and a test
 * pins it.
 *
 * Pure and React-free (IC5), and it takes the child's definition as an
 * *argument* rather than fetching it — exactly as `crewMemberGraph` takes the
 * lead's nodes. The canvas owns the `useQuery`; this owns the geometry.
 *
 * ## The group node is the real step
 *
 * The frame is not a synthetic node wrapping the step: it *is* the step's own
 * node, re-typed and given a size. That single decision answers three React
 * Flow problems at once:
 *
 * - **Edges need no rewriting.** The node keeps its id and its manifest
 *   handles, so every connection into and out of the step still lands where it
 *   did — the frame simply becomes the shape those handles sit on.
 * - **The frame can be dragged.** `handleNodesChange` deliberately drops
 *   position changes for synthetic ids (they have no stored layout), so a
 *   synthetic frame would be nailed to the canvas.
 * - **Parent-before-child ordering is free.** React Flow requires a parent to
 *   precede its children in the nodes array; real nodes already come first,
 *   and the projection is appended.
 *
 * ## Refusals
 *
 * Two refusals, and both are load-bearing. A **cycle** would recurse forever,
 * so it is a correctness rule rather than a taste one. **Empty** is a real
 * "nothing to draw". The third — *too-large* — is now only a render-cost
 * ceiling (`MAX_CHILD_NODES`); it used to also refuse on the child's pixel
 * span, and that check is gone. The refusal carries its reason so the tile can
 * say why instead of silently doing nothing.
 */

import type { Edge } from '@xyflow/react';

import { edgeId, type CanvasNode } from './convert';
import { TILE_SIZE } from './tiles';
import type { FlowDefinition, NodeManifest } from './types';

/** Room between the child's bounding box and the frame's edge. */
const FRAME_PADDING = 24;
/** The header strip: the child's name, its step count, and the collapse and
 *  edit controls. Also the frame's only drag handle. */
export const FRAME_HEADER = 56;

/**
 * The render-cost ceiling, and nothing more than that.
 *
 * It used to be 12, with the reason "above this the frame stops being a preview
 * and starts being a second canvas". Under D1 the frame **is** a second canvas,
 * deliberately — so that reason is gone, and what is left is only how many
 * tiles the browser should be asked to paint inside one frame. 12 refused most
 * real workflows: a flow of twenty steps is ordinary, and a canvas that answers
 * "expand" with "too big" on the ordinary case has not shipped the feature.
 *
 * The geometry caps that sat beside it (900×700px of child span) are **gone**
 * rather than re-thresholded. A child laid out sparsely is not a child that is
 * too big, and with auto-fit on expand the frame's pixel span stopped being a
 * reason to refuse anything — the viewport moves to meet it.
 */
const MAX_CHILD_NODES = 100;

/** The id of a projected child node. Real ids are minted as `{base}_{n}`
 *  (`convert.ts::newNodeInstance`) and can never collide with a prefixed
 *  namespace, which is what lets `graphToFlow` strip by prefix alone. */
export function subflowNodeId(stepId: string, childNodeId: string): string {
  return `sub:${stepId}:${childNodeId}`;
}

/** The inverse of `subflowNodeId`, for a click handler that has only the id.
 *  Step ids cannot contain `:` (they are `{base}_{n}`), so the first two
 *  segments are unambiguous and the rest is the child's own id. */
export function parseSubflowNodeId(
  id: string,
): { stepId: string; childNodeId: string } | null {
  if (!id.startsWith('sub:')) return null;
  const rest = id.slice('sub:'.length);
  const split = rest.indexOf(':');
  if (split <= 0) return null;
  return { stepId: rest.slice(0, split), childNodeId: rest.slice(split + 1) };
}

export function subflowEdgeId(stepId: string, childEdgeId: string): string {
  return `subedge:${stepId}:${childEdgeId}`;
}

/** True for anything this module projects. Defined in `projection-ids`
 *  alongside every other prefix `graphToFlow` strips, and wired into the same
 *  two places as its member counterpart: the strip, and `member-dims`'s
 *  change partition. */
export { isSubflowProjectionId } from './projection-ids';

export type SubflowRefusal =
  /** The child (transitively) runs the flow being expanded. */
  | 'cycle'
  /** Big enough that the frame would swallow the canvas. */
  | 'too-large'
  /** Nothing to draw — a child with no steps yet. */
  | 'empty';

export type SubflowProjection =
  | {
      readonly kind: 'expanded';
      /** The size to give the step's own node, so it becomes the frame. */
      readonly width: number;
      readonly height: number;
      readonly nodes: CanvasNode[];
      readonly edges: Edge[];
    }
  | { readonly kind: 'refused'; readonly reason: SubflowRefusal };

/**
 * Project `child` into a frame anchored on the step `stepId`.
 *
 * `ancestors` is every flow already open above this one — the expanding flow
 * included. A child that appears in it is refused: the engine bounds nesting
 * at three levels, but a cycle would recurse until the browser gave up, and
 * "expand" is not the moment to discover your flow references itself.
 */
export function projectSubflow({
  stepId,
  childFlowId,
  child,
  manifests,
  ancestors,
}: {
  stepId: string;
  childFlowId: string;
  child: FlowDefinition;
  manifests: Map<string, NodeManifest>;
  ancestors: ReadonlySet<string>;
}): SubflowProjection {
  if (ancestors.has(childFlowId)) return { kind: 'refused', reason: 'cycle' };

  const childNodes = child.nodes ?? [];
  if (childNodes.length === 0) return { kind: 'refused', reason: 'empty' };
  if (childNodes.length > MAX_CHILD_NODES) return { kind: 'refused', reason: 'too-large' };

  /* Positions are taken as saved and normalised to the frame's origin, so the
     child reads the way its author laid it out. Nothing is re-laid-out: a
     preview that arranges the steps differently from the editor it opens is a
     preview of a flow that does not exist. */
  const xs = childNodes.map((node) => node.position[0]);
  const ys = childNodes.map((node) => node.position[1]);
  const minX = Math.min(...xs);
  const minY = Math.min(...ys);
  const spanX = Math.max(...xs) - minX + TILE_SIZE;
  const spanY = Math.max(...ys) - minY + TILE_SIZE;

  const nodes: CanvasNode[] = childNodes.map((instance) => ({
    id: subflowNodeId(stepId, instance.id),
    type: 'tamtree',
    /* Positions inside a group are relative to the parent (React Flow's
       `extent: 'parent'` contract), which is why they are normalised rather
       than absolute. */
    position: {
      x: instance.position[0] - minX + FRAME_PADDING,
      y: instance.position[1] - minY + FRAME_HEADER,
    },
    parentId: stepId,
    extent: 'parent',
    /* Read-only inside, per the phase-2 decision: editing always drills in.
       Non-draggable also means a finger landing inside the frame pans the
       canvas instead of dragging a step nobody can save. */
    draggable: false,
    selectable: false,
    connectable: false,
    deletable: false,
    /* CP-CC2: React Flow v12 hides a node until it has dimensions, and cannot
       retain *measured* dimensions across renders for re-projected objects
       (fresh references every render). Without these the whole frame would be
       `visibility:hidden` forever — the same trap `member-dims.ts` documents.
       The tile is a fixed `TILE_SIZE`×`TILE_SIZE` box, so these are exact,
       not estimates. */
    initialWidth: TILE_SIZE,
    initialHeight: TILE_SIZE,
    /* Above the frame they sit in, which is itself lifted above the parent's
       other nodes so its header stays reachable. */
    zIndex: 2,
    data: {
      instance,
      manifest: manifests.get(instance.type),
      runStatus: 'idle' as const,
    },
  }));

  const edges: Edge[] = (child.connections ?? []).map((connection) => ({
    id: subflowEdgeId(stepId, edgeId(connection)),
    source: subflowNodeId(stepId, connection.from_node),
    target: subflowNodeId(stepId, connection.to_node),
    sourceHandle: `out-${connection.from_port ?? 'main'}`,
    targetHandle: `in-${connection.to_port ?? 'main'}`,
    type: 'data',
    selectable: false,
    deletable: false,
    focusable: false,
    // The child flow's own wiring, drawn read-only inside the frame. Editing it
    // belongs in the child, which is what the drill-in is for.
    reconnectable: false,
  }));

  return {
    kind: 'expanded',
    width: spanX + FRAME_PADDING * 2,
    height: spanY + FRAME_HEADER + FRAME_PADDING,
    nodes,
    edges,
  };
}
