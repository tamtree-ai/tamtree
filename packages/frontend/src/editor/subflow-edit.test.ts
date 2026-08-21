import { describe, expect, it } from 'vitest';

import { applyChildChanges } from './subflow-edit';
import { FRAME_HEADER, FRAME_PADDING } from './subflow-projection';
import { DEFAULT_NODE_SETTINGS, type FlowDefinition } from './types';

function instance(id: string, x: number, y: number) {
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

function child(): FlowDefinition {
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes: [instance('fetch', 100, 100), instance('shape', 340, 100)],
    connections: [{ from_node: 'fetch', from_port: 'main', to_node: 'shape', to_port: 'main' }],
    nodes_in_order: ['fetch', 'shape'],
  } as unknown as FlowDefinition;
}

const ORIGIN = { x: 100, y: 100 };
/** Where a child node at `(x, y)` sits inside the frame. */
const relative = (x: number, y: number) => ({
  x: x - ORIGIN.x + FRAME_PADDING,
  y: y - ORIGIN.y + FRAME_HEADER,
});

describe('applyChildChanges', () => {
  it('moves a step and writes back the child’s own coordinates', () => {
    const moved = applyChildChanges(
      child(),
      [{ id: 'fetch', type: 'position', position: relative(220, 260) }],
      ORIGIN,
    );
    expect(moved.nodes.find((n) => n.id === 'fetch')!.position).toEqual([220, 260]);
    // The step nobody dragged keeps its object, which is what makes the history
    // snapshot shallow.
    const before = child();
    expect(moved.nodes.find((n) => n.id === 'shape')!.position).toEqual(
      before.nodes[1].position,
    );
  });

  it('round-trips a drag to a negative frame position', () => {
    /* Dragging above or left of the pinned origin puts the frame-relative
       position below zero. The conversion has to survive that — it is exactly
       the case the pinned origin exists to allow. */
    const moved = applyChildChanges(
      child(),
      [{ id: 'fetch', type: 'position', position: { x: 0, y: 0 } }],
      ORIGIN,
    );
    expect(moved.nodes.find((n) => n.id === 'fetch')!.position).toEqual([
      ORIGIN.x - FRAME_PADDING,
      ORIGIN.y - FRAME_HEADER,
    ]);
  });

  it('returns the same definition when nothing the document cares about changed', () => {
    /* Dimensions are a measurement React Flow made about the DOM and selection
       is view state the canvas owns. Treating either as an edit would mark a
       child dirty for being looked at, and would fill the undo stack with
       entries nobody made. */
    const before = child();
    expect(
      applyChildChanges(
        before,
        [
          { id: 'fetch', type: 'dimensions', dimensions: { width: 60, height: 60 } },
          { id: 'fetch', type: 'select', selected: true },
        ],
        ORIGIN,
      ),
    ).toBe(before);
    // And a position change that lands where the step already is.
    expect(
      applyChildChanges(before, [{ id: 'fetch', type: 'position', position: relative(100, 100) }], ORIGIN),
    ).toBe(before);
    expect(applyChildChanges(before, [], ORIGIN)).toBe(before);
  });

  it('takes a removed step’s wiring with it', () => {
    /* Left behind, a connection naming a node that is gone saves cleanly and
       fails at run time with "unknown node" — the failure the parent's rename
       path is written to avoid, and there is no reason for the child's to be
       any more forgiving. */
    const after = applyChildChanges(child(), [{ id: 'shape', type: 'remove' }], ORIGIN);
    expect(after.nodes.map((n) => n.id)).toEqual(['fetch']);
    expect(after.connections).toEqual([]);
    expect(after.nodes_in_order).toEqual(['fetch']);
  });

  it('leaves an empty child alone', () => {
    const empty = { ...child(), nodes: [] } as unknown as FlowDefinition;
    expect(applyChildChanges(empty, [{ id: 'x', type: 'remove' }], ORIGIN)).toBe(empty);
  });
});
