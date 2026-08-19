import { describe, expect, it } from 'vitest';

import type { RunNode } from './run-tree';
import { CHILD_PAGE, groupIds, subtreeHasFailure, visibleRows } from './tree-state';

function node(id: string, overrides: Partial<RunNode> = {}): RunNode {
  return {
    id,
    kind: 'step',
    label: id,
    path: id,
    status: 'succeeded',
    ...overrides,
  };
}

/** A run with a sub-flow, a loop, and a failure buried in the sub-flow. */
function tree(): RunNode {
  return node('', {
    kind: 'run',
    label: 'Run',
    children: [
      node('fetch'),
      node('enrich', {
        kind: 'subrun',
        status: 'failed',
        children: [node('enrich.format', { status: 'failed' })],
      }),
      node('batch', {
        kind: 'loop',
        children: [
          node('batch:0', { kind: 'iteration', label: 'Pass 1' }),
          node('batch:1', { kind: 'iteration', label: 'Pass 2' }),
        ],
      }),
    ],
  });
}

function ids(root: RunNode, options: Parameters<typeof visibleRows>[1]): string[] {
  return visibleRows(root, options).map((row) => row.id);
}

describe('visibleRows', () => {
  it('opens everything except a loop by default', () => {
    // A loop has as many children as the data had items, and its own row
    // already carries the rolled-up worst status.
    expect(ids(tree(), { overrides: {} })).toEqual(['', 'fetch', 'enrich', 'enrich.format', 'batch']);
  });

  it('follows an explicit decision over the default, in both directions', () => {
    expect(ids(tree(), { overrides: { batch: true } })).toContain('batch:0');
    expect(ids(tree(), { overrides: { enrich: false } })).not.toContain('enrich.format');
  });

  it('keeps only the branches with a failure in them, and always the root', () => {
    expect(ids(tree(), { overrides: {}, errorsOnly: true })).toEqual([
      '',
      'enrich',
      'enrich.format',
    ]);
  });

  it('pages a long child list rather than drawing a thousand rows', () => {
    const passes = Array.from({ length: 120 }, (_, index) =>
      node(`batch:${index}`, { kind: 'iteration', label: `Pass ${index + 1}` }),
    );
    const root = node('', {
      kind: 'run',
      label: 'Run',
      children: [node('batch', { kind: 'loop', children: passes })],
    });
    const rows = visibleRows(root, { overrides: { batch: true } });
    // Root + loop + one page of passes + the row that says how many are left.
    expect(rows).toHaveLength(2 + CHILD_PAGE + 1);
    const last = rows[rows.length - 1];
    expect(last.kind === 'more' && last.total).toBe(120);

    const more = visibleRows(root, {
      overrides: { batch: true },
      shownChildren: { batch: CHILD_PAGE * 2 },
    });
    expect(more).toHaveLength(2 + CHILD_PAGE * 2 + 1);
  });

  it('reports the level each row is drawn at, for aria-level and the indent', () => {
    const rows = visibleRows(tree(), { overrides: {} });
    expect(rows.map((row) => row.level)).toEqual([0, 1, 1, 2, 1]);
  });
});

describe('subtreeHasFailure', () => {
  it('sees a failure through a collapsed ancestor', () => {
    expect(subtreeHasFailure(tree())).toBe(true);
    expect(subtreeHasFailure(node('fetch'))).toBe(false);
  });
});

describe('groupIds', () => {
  it('names every row Collapse all has to close', () => {
    expect(groupIds(tree())).toEqual(['', 'enrich', 'batch']);
  });
});
