import { describe, expect, it } from 'vitest';

import type { RunNode } from './run-tree';
import {
  CHILD_PAGE,
  groupIds,
  nodeMatches,
  normaliseQuery,
  subtreeHasFailure,
  subtreeMatches,
  visibleRows,
} from './tree-state';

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

  it('pages the run’s own steps too — §8.5’s case is a flat run, not a loop', () => {
    // §8.5 asks for windowing "at hundreds of steps", and the answer is that
    // there is nothing special about the root: `visibleRows` caps every sibling
    // list it walks, so a 500-step flat run draws one page and a count. This is
    // the claim that made virtualisation unnecessary, and it was only ever
    // tested one level down.
    const steps = Array.from({ length: 500 }, (_, index) => node(`step-${index}`));
    const root = node('', { kind: 'run', label: 'Run', children: steps });
    const rows = visibleRows(root, { overrides: {} });
    expect(rows).toHaveLength(1 + CHILD_PAGE + 1);
    const last = rows[rows.length - 1];
    expect(last.kind === 'more' && last.total).toBe(500);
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

describe('search (§4.9)', () => {
  it('normalises whitespace-only input to "no query"', () => {
    expect(normaliseQuery('   ')).toBeNull();
    expect(normaliseQuery(undefined)).toBeNull();
    expect(normaliseQuery('  Fetch ')).toBe('fetch');
  });

  it('searches the name, the technical id and the description', () => {
    // §4.3 moved the id off the row and into its title, so a search that read
    // only what is drawn would make it unfindable on the one surface that used
    // to print it.
    const step = node('fetch_orders', {
      displayName: 'Fetch orders',
      description: 'Reads today’s orders from the shop',
    });
    expect(nodeMatches(step, 'fetch orders')).toBe(true); // the name
    expect(nodeMatches(step, 'fetch_orders')).toBe(true); // the id
    expect(nodeMatches(step, 'shop')).toBe(true); // the description
    expect(nodeMatches(step, 'refund')).toBe(false);
  });

  it('keeps a branch whose descendant matched', () => {
    expect(subtreeMatches(tree(), 'format')).toBe(true);
    expect(subtreeMatches(node('fetch'), 'format')).toBe(false);
  });

  it('draws only the path to what matched, and always the root', () => {
    expect(ids(tree(), { overrides: {}, query: 'format' })).toEqual([
      '',
      'enrich',
      'enrich.format',
    ]);
  });

  it('opens a collapsed group to show the match inside it', () => {
    // The case that makes this load-bearing: a loop is collapsed by default,
    // so filtering its passes and drawing it closed would report "nothing
    // matched" with the match one row away.
    expect(ids(tree(), { overrides: {}, query: 'pass 2' })).toEqual(['', 'batch', 'batch:1']);
  });

  it('leaves the reader’s own collapse alone once the box is cleared', () => {
    const overrides = { enrich: false };
    expect(ids(tree(), { overrides, query: 'format' })).toContain('enrich.format');
    expect(ids(tree(), { overrides })).not.toContain('enrich.format');
  });

  it('combines with Problems only rather than replacing it', () => {
    // `fetch` matches the query and has no failure; `enrich.format` is both.
    expect(ids(tree(), { overrides: {}, query: 'f', errorsOnly: true })).toEqual([
      '',
      'enrich',
      'enrich.format',
    ]);
  });

  it('empties to the root alone when nothing matches', () => {
    expect(ids(tree(), { overrides: {}, query: 'nothing here' })).toEqual(['']);
  });
});
