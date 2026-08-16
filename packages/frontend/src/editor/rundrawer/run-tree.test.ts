import { describe, expect, it } from 'vitest';

import type { StepOut } from '../../lib/flows';
import {
  ancestorIds,
  buildRunTree,
  deepestFailure,
  flattenTree,
  parseSegment,
  worstStatus,
  type RunNode,
} from './run-tree';

function step(node_id: string, overrides: Partial<StepOut> = {}): StepOut {
  return {
    step_index: 0,
    node_id,
    node_type: 'tamtree.set_fields',
    status: 'succeeded',
    output_ref: null,
    duration_ms: 10,
    error: null,
    tokens_in: 0,
    tokens_out: 0,
    cost_usd: 0,
    model: null,
    provider: null,
    started_at: null,
    finished_at: null,
    iteration: null,
    items_in: null,
    items_out: null,
    ports: null,
    ...overrides,
  };
}

/** The flow on the canvas. Only its node ids matter: they decide which tree
 *  rows are allowed to claim a canvas selection. */
const FLOW = { nodes: [{ id: 'fetch' }, { id: 'enrich' }, { id: 'batch' }] } as Parameters<
  typeof buildRunTree
>[1];

/** The rows of a fully expanded tree, as `id` strings — what the drawer draws. */
function rows(root: RunNode): string[] {
  return flattenTree(root, () => true).map(({ node, level }) => `${'  '.repeat(level)}${node.id}`);
}

describe('parseSegment', () => {
  it('reads a loop pass as a node and an index', () => {
    expect(parseSegment('batch:3')).toEqual({ nodeId: 'batch', iteration: 3 });
  });

  it('leaves a colon that is not a pass marker inside the name', () => {
    // The engine can never emit this (`_LOOP_ID_RE` forbids `:` in a loop id),
    // but an imported flow is not bound by that rule, and inventing a pass that
    // never ran is worse than printing an odd name.
    expect(parseSegment('ns:lookup')).toEqual({ nodeId: 'ns:lookup' });
    expect(parseSegment('batch:-1')).toEqual({ nodeId: 'batch:-1' });
  });
});

describe('worstStatus', () => {
  it('lets a failure beat everything, including a run still going', () => {
    expect(worstStatus(['succeeded', 'running', 'failed'])).toBe('failed');
    expect(worstStatus(['succeeded', 'skipped', 'running'])).toBe('running');
    expect(worstStatus(['succeeded', 'skipped'])).toBe('skipped');
    expect(worstStatus([])).toBe('idle');
  });
});

describe('buildRunTree', () => {
  it('nests a sub-flow’s steps under the step that invoked it', () => {
    const tree = buildRunTree(
      [
        step('fetch', { step_index: 0 }),
        step('enrich.format', { step_index: 0 }),
        step('enrich.send', { step_index: 1 }),
        step('enrich', { step_index: 1 }),
      ],
      FLOW,
    );
    expect(rows(tree)).toEqual(['', '  fetch', '  enrich', '    enrich.format', '    enrich.send']);
  });

  it('calls a step with steps under it a sub-flow, whichever row arrived first', () => {
    // A sub-flow's invoking step writes its own row *after* the steps inside
    // it, so the builder meets the same node twice in either order. Both must
    // land on one node, and it must keep the kind that describes it best.
    const childFirst = buildRunTree([step('enrich.format'), step('enrich')], FLOW);
    const parentFirst = buildRunTree([step('enrich'), step('enrich.format')], FLOW);
    for (const tree of [childFirst, parentFirst]) {
      const enrich = tree.children?.[0];
      expect(enrich?.kind).toBe('subrun');
      expect(enrich?.children).toHaveLength(1);
    }
  });

  it('collapses loop passes under one loop row', () => {
    const tree = buildRunTree(
      [
        step('batch:0.send', { step_index: 0 }),
        step('batch:1.send', { step_index: 0 }),
        step('batch', { step_index: 2 }),
      ],
      FLOW,
    );
    expect(rows(tree)).toEqual([
      '',
      '  batch',
      '    batch:0',
      '      batch:0.send',
      '    batch:1',
      '      batch:1.send',
    ]);
    const loop = tree.children?.[0];
    expect(loop?.kind).toBe('loop');
    expect(loop?.children?.map((pass) => pass.label)).toEqual(['Pass 1', 'Pass 2']);
    expect(loop?.children?.map((pass) => pass.iterationIndex)).toEqual([0, 1]);
  });

  it('shows a failure deep in a sub-flow at every ancestor without expanding', () => {
    const tree = buildRunTree(
      [
        step('fetch'),
        step('enrich.inner.boom', { status: 'failed', error: { message: 'boom' } }),
        step('enrich'),
      ],
      FLOW,
    );
    expect(tree.status).toBe('failed');
    expect(tree.children?.find((node) => node.id === 'enrich')?.status).toBe('failed');
    // …and the jump lands on the step that actually threw, not the sub-flow row
    // that merely contains it.
    expect(deepestFailure(tree)?.id).toBe('enrich.inner.boom');
  });

  it('claims a canvas node only for a step of this flow', () => {
    const tree = buildRunTree([step('fetch'), step('enrich.fetch')], FLOW);
    const [fetch, enrich] = tree.children ?? [];
    expect(fetch.stepId).toBe('fetch');
    // `enrich.fetch` shares a name with a node on this canvas and is not it.
    // Selecting it must not select the unrelated tile.
    expect(enrich.children?.[0].stepId).toBeUndefined();
  });

  it('keeps unmeasured counts distinct from measured zeroes', () => {
    const tree = buildRunTree(
      [
        step('fetch', { items_in: 0, items_out: 5 }),
        step('enrich', { items_in: null, items_out: null }),
      ],
      FLOW,
    );
    const [fetch, enrich] = tree.children ?? [];
    expect([fetch.itemsIn, fetch.itemsOut]).toEqual([0, 5]);
    // A pre-S2 row reports nothing rather than reporting nothing *happened*.
    expect([enrich.itemsIn, enrich.itemsOut]).toEqual([undefined, undefined]);
  });

  it('reports a sub-flow’s own handback, not the sum of its internals', () => {
    // Summing the children would count items moving *between* the child flow's
    // steps as though they had all arrived here.
    const tree = buildRunTree(
      [
        step('enrich.a', { items_in: 5, items_out: 5 }),
        step('enrich.b', { items_in: 5, items_out: 2 }),
        step('enrich', { items_in: 5, items_out: 2 }),
      ],
      FLOW,
    );
    expect(tree.children?.[0].itemsOut).toBe(2);
  });

  it('rolls counts up only into a group that measured none of its own', () => {
    const tree = buildRunTree(
      [step('batch:0.send', { items_out: 1 }), step('batch:1.send', { items_out: 1 })],
      FLOW,
    );
    // No row exists for `batch` itself yet — mid-run, the loop has not
    // collected — so the loop row answers from what its passes did.
    expect(tree.children?.[0].itemsOut).toBe(2);
  });

  it('orders a group by where it started, not by where its own row landed', () => {
    const tree = buildRunTree(
      [
        step('enrich.first', { step_index: 0 }),
        step('fetch', { step_index: 1 }),
        step('enrich', { step_index: 9 }),
      ],
      FLOW,
    );
    expect(tree.children?.map((node) => node.id)).toEqual(['enrich', 'fetch']);
  });

  it('renders a run recorded before the counts shipped, degraded not broken', () => {
    const tree = buildRunTree([step('fetch'), step('enrich.format')], FLOW);
    expect(rows(tree)).toEqual(['', '  fetch', '  enrich', '    enrich.format']);
    expect(tree.children?.[0].itemsIn).toBeUndefined();
  });

  it('skips a row with no coordinates rather than dropping the tree', () => {
    const tree = buildRunTree([step('fetch'), step(null as unknown as string)], FLOW);
    expect(tree.children?.map((node) => node.id)).toEqual(['fetch']);
  });
});

describe('ancestorIds', () => {
  it('names every row that has to be open for a step to be visible', () => {
    expect(ancestorIds('enrich.inner.boom')).toEqual(['', 'enrich', 'enrich.inner']);
  });

  it('counts a loop and its pass as two ancestors, not one', () => {
    // Slicing on dots alone would skip the loop row and leave the pass hidden
    // under a collapsed parent.
    expect(ancestorIds('batch:3.send')).toEqual(['', 'batch', 'batch:3']);
    expect(ancestorIds('batch:3')).toEqual(['', 'batch']);
  });

  it('gives a top-level step just the root', () => {
    expect(ancestorIds('fetch')).toEqual(['']);
  });
});

describe('flattenTree', () => {
  it('hides the children of a collapsed row', () => {
    const tree = buildRunTree([step('fetch'), step('enrich.format')], FLOW);
    const visible = flattenTree(tree, (node) => node.kind === 'run');
    expect(visible.map(({ node }) => node.id)).toEqual(['', 'fetch', 'enrich']);
  });
});
