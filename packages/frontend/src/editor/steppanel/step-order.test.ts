import { describe, expect, it } from 'vitest';

import { stepNeighbours, stepOrder } from './step-order';

describe('stepOrder', () => {
  it('puts ancestors before descendants regardless of the given order', () => {
    // Declared last-first: creation order is exactly what this must ignore.
    const order = stepOrder(
      ['send', 'format', 'trigger'],
      [
        { source: 'trigger', target: 'format' },
        { source: 'format', target: 'send' },
      ],
    );
    expect(order).toEqual(['trigger', 'format', 'send']);
  });

  it('breaks ties by the given order, so the result is stable', () => {
    const edges = [
      { source: 'trigger', target: 'a' },
      { source: 'trigger', target: 'b' },
    ];
    expect(stepOrder(['trigger', 'a', 'b'], edges)).toEqual(['trigger', 'a', 'b']);
    expect(stepOrder(['trigger', 'b', 'a'], edges)).toEqual(['trigger', 'b', 'a']);
  });

  it('emits every node exactly once across a diamond', () => {
    const order = stepOrder(
      ['trigger', 'left', 'right', 'merge'],
      [
        { source: 'trigger', target: 'left' },
        { source: 'trigger', target: 'right' },
        { source: 'left', target: 'merge' },
        { source: 'right', target: 'merge' },
      ],
    );
    expect(order).toEqual(['trigger', 'left', 'right', 'merge']);
    expect(new Set(order).size).toBe(4);
  });

  it('degrades on a cycle rather than dropping or throwing', () => {
    // The editor lets a draft be cyclic; the nav still has to name every step.
    const order = stepOrder(
      ['trigger', 'a', 'b'],
      [
        { source: 'trigger', target: 'a' },
        { source: 'a', target: 'b' },
        { source: 'b', target: 'a' },
      ],
    );
    expect(order).toHaveLength(3);
    expect(new Set(order)).toEqual(new Set(['trigger', 'a', 'b']));
    expect(order[0]).toBe('trigger');
  });

  it('ignores a self-edge instead of stranding the node', () => {
    const order = stepOrder(['a', 'b'], [{ source: 'a', target: 'a' }, { source: 'a', target: 'b' }]);
    expect(order).toEqual(['a', 'b']);
  });

  it('ignores edges naming a node that is not in the list', () => {
    // Mid-delete, or a subflow's internal edge. Counting it would leave `b`
    // at indegree 1 with nothing left to decrement it.
    const order = stepOrder(['a', 'b'], [{ source: 'ghost', target: 'b' }]);
    expect(order).toEqual(['a', 'b']);
  });

  it('handles an empty flow', () => {
    expect(stepOrder([], [])).toEqual([]);
  });
});

describe('stepNeighbours', () => {
  const order = ['trigger', 'format', 'send'];

  it('numbers from 1 and names both neighbours in the middle', () => {
    expect(stepNeighbours('format', order)).toEqual({
      position: 2,
      total: 3,
      previous: 'trigger',
      next: 'send',
    });
  });

  it('does not wrap at either end', () => {
    expect(stepNeighbours('trigger', order).previous).toBeNull();
    expect(stepNeighbours('send', order).next).toBeNull();
  });

  it('reports position 0 for a step that is not in the order', () => {
    expect(stepNeighbours('gone', order)).toEqual({
      position: 0,
      total: 3,
      previous: null,
      next: null,
    });
  });
});
