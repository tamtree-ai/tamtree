import { describe, expect, it } from 'vitest';

import { graphToFlow } from './convert';
import { isProjectedId } from './projection-ids';
import {
  isSubflowProjectionId,
  parseSubflowNodeId,
  projectSubflow,
  subflowNodeId,
  FRAME_HEADER,
} from './subflow-projection';
import { DEFAULT_NODE_SETTINGS, type FlowDefinition, type NodeManifest } from './types';

const MANIFESTS = new Map<string, NodeManifest>();

function node(id: string, x: number, y: number) {
  return {
    id,
    type: 'tamtree.set',
    type_version: 1,
    params: {},
    position: [x, y] as [number, number],
    settings: DEFAULT_NODE_SETTINGS,
    credentials: {},
  };
}

function child(nodes: ReturnType<typeof node>[], connections: FlowDefinition['connections'] = []) {
  return {
    flow_type: 'pipeline',
    nodes,
    connections,
    nodes_in_order: nodes.map((n) => n.id),
  } as FlowDefinition;
}

const project = (definition: FlowDefinition, ancestors: string[] = []) =>
  projectSubflow({
    stepId: 'each',
    childFlowId: 'child-1',
    child: definition,
    manifests: MANIFESTS,
    ancestors: new Set(ancestors),
  });

describe('projectSubflow geometry (T2.7)', () => {
  it('normalises the child to the frame and keeps the author’s layout', () => {
    // A preview that arranges the steps differently from the editor it opens
    // is a preview of a flow that does not exist.
    const result = project(child([node('a', 400, 200), node('b', 640, 200)]));
    expect(result.kind).toBe('expanded');
    if (result.kind !== 'expanded') return;

    const [a, b] = result.nodes;
    expect(a.position).toEqual({ x: 24, y: FRAME_HEADER });
    expect(b.position.x - a.position.x).toBe(240); // the gap they were saved with
    expect(a.parentId).toBe('each');
    expect(a.extent).toBe('parent');
  });

  it('seeds first-paint dimensions, or React Flow never shows the frame', () => {
    // CP-CC2: v12 hides a node until it has dimensions and cannot retain
    // measured ones for re-projected objects.
    const result = project(child([node('a', 0, 0)]));
    if (result.kind !== 'expanded') return;
    // W2.5: TILE_SIZE moved 72 → 60.
    expect(result.nodes[0].initialWidth).toBe(60);
    expect(result.nodes[0].initialHeight).toBe(60);
  });

  it('makes everything inside read-only', () => {
    // Editing always drills in; a non-draggable child also means a finger
    // inside the frame pans the canvas.
    const result = project(child([node('a', 0, 0)]));
    if (result.kind !== 'expanded') return;
    const [a] = result.nodes;
    expect(a.draggable).toBe(false);
    expect(a.selectable).toBe(false);
    expect(a.connectable).toBe(false);
    expect(a.deletable).toBe(false);
  });

  it('prefixes edges and rewires them to the projected ids', () => {
    const result = project(
      child([node('a', 0, 0), node('b', 240, 0)], [{ from_node: 'a', from_port: 'main', to_node: 'b', to_port: 'main' }]),
    );
    if (result.kind !== 'expanded') return;
    expect(result.edges[0].source).toBe(subflowNodeId('each', 'a'));
    expect(result.edges[0].target).toBe(subflowNodeId('each', 'b'));
    expect(isSubflowProjectionId(result.edges[0].id)).toBe(true);
  });
});

describe('projectSubflow refusals (T2.11)', () => {
  it('refuses a child that runs the flow being expanded', () => {
    // A cycle would recurse until the browser gave up.
    expect(project(child([node('a', 0, 0)]), ['child-1'])).toEqual({
      kind: 'refused',
      reason: 'cycle',
    });
  });

  it('projects the sizes the old 12-node cap refused', () => {
    /* D4. The cap was 12 with the reason "above this the frame stops being a
       preview and starts being a second canvas"; under D1 the frame *is* a
       second canvas, deliberately, so what is left is a render-cost ceiling.
       12 refused most real workflows — a flow of twenty steps is ordinary. */
    const many = Array.from({ length: 40 }, (_, i) => node(`n${i}`, i * 40, 0));
    expect(project(child(many)).kind).toBe('expanded');
  });

  it('still refuses a child past the render-cost ceiling', () => {
    const tooMany = Array.from({ length: 101 }, (_, i) => node(`n${i}`, i * 40, 0));
    expect(project(child(tooMany))).toEqual({ kind: 'refused', reason: 'too-large' });
    const atTheCap = Array.from({ length: 100 }, (_, i) => node(`n${i}`, i * 40, 0));
    expect(project(child(atTheCap)).kind).toBe('expanded');
  });

  it('no longer refuses on the child’s pixel span at all', () => {
    /* The geometry caps (900×700) are deleted rather than re-thresholded: a
       child laid out sparsely is not a child that is too big, and with auto-fit
       on expand the frame's span stopped being a reason to refuse anything —
       the viewport moves to meet it. */
    const sparse = child([node('a', 0, 0), node('b', 6000, 4000)]);
    expect(project(sparse).kind).toBe('expanded');
  });

  it('refuses a child with nothing in it', () => {
    expect(project(child([]))).toEqual({ kind: 'refused', reason: 'empty' });
  });
});

describe('the IC1 invariant: projections never serialize (T2.7)', () => {
  it('strips projected nodes and edges out of graphToFlow', () => {
    // Non-negotiable: any path where these reach the draft corrupts somebody's
    // flow. Stripped unconditionally, however the canvas wires the merge.
    const result = project(
      child([node('a', 0, 0), node('b', 240, 0)], [{ from_node: 'a', from_port: 'main', to_node: 'b', to_port: 'main' }]),
    );
    if (result.kind !== 'expanded') return;

    const real = {
      id: 'each',
      type: 'tamtree' as const,
      position: { x: 0, y: 0 },
      data: {
        instance: node('each', 0, 0),
        manifest: undefined,
        runStatus: 'idle' as const,
      },
    };
    const previous: FlowDefinition = child([node('each', 0, 0)]);

    const saved = graphToFlow(
      [real, ...result.nodes],
      result.edges,
      previous,
      {},
    );

    expect(saved.nodes.map((n) => n.id)).toEqual(['each']);
    expect(saved.nodes.some((n) => isProjectedId(n.id))).toBe(false);
    expect(saved.connections).toEqual([]);
  });
});

describe('parseSubflowNodeId (T2.10)', () => {
  it('round-trips the id a tapped child node carries', () => {
    // The click handler has only the id, and needs both halves to open the
    // right child on the right step.
    expect(parseSubflowNodeId(subflowNodeId('each', 'shape'))).toEqual({
      stepId: 'each',
      childNodeId: 'shape',
    });
  });

  it('keeps a child id that contains a colon intact', () => {
    // Step ids are `{base}_{n}` and cannot contain a colon, so the split is
    // unambiguous however exotic the child's own id gets.
    expect(parseSubflowNodeId('sub:each:member:0')).toEqual({
      stepId: 'each',
      childNodeId: 'member:0',
    });
  });

  it('ignores anything that is not a projected node', () => {
    expect(parseSubflowNodeId('each')).toBeNull();
    expect(parseSubflowNodeId('member:agent:0')).toBeNull();
    expect(parseSubflowNodeId('sub:')).toBeNull();
  });
});
