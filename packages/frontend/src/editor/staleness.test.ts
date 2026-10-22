import { describe, expect, it } from 'vitest';

import { changedSince, staleDownstream } from './staleness';
import type { FlowDefinition } from './types';

const node = (id: string, params: Record<string, unknown> = {}, x = 0) => ({
  id,
  type: 't',
  type_version: 1,
  params,
  position: [x, 0] as [number, number],
  settings: { retry_on_fail: false, max_retries: 0, on_error: 'stop' as const, timeout_s: null },
  credentials: {},
});

describe('staleness (6.1)', () => {
  it('a step whose behaviour changed, or that is new, changed since the run', () => {
    const ran = { nodes: [node('a', { x: 1 }), node('b'), node('c')] } as unknown as FlowDefinition;
    const draft = {
      // `a` moved only (position is not behaviour); `b` changed; `d` is new.
      nodes: [node('a', { x: 1 }, 300), node('b', { y: 2 }), node('c'), node('d')],
    } as unknown as FlowDefinition;
    expect([...changedSince(ran, draft)].sort()).toEqual(['b', 'd']);
  });

  it('ignores key order and empty values, as a run snapshot read back from JSONB has them', () => {
    const ran = {
      nodes: [{ ...node('a', { b: 1, a: { y: 2, x: 1 } }), settings: undefined, credentials: undefined }],
    } as unknown as FlowDefinition;
    const draft = {
      nodes: [{ ...node('a', { a: { x: 1, y: 2 }, b: 1 }), settings: {}, credentials: {} }],
    } as unknown as FlowDefinition;
    expect([...changedSince(ran, draft)]).toEqual([]);
  });

  it('everything downstream of a changed step has a stale input', () => {
    const edges = [
      { from_node: 'a', to_node: 'b' },
      { from_node: 'b', to_node: 'c' },
      { from_node: 'c', to_node: 'd' },
      { from_node: 'x', to_node: 'd' },
    ];
    expect([...staleDownstream(new Set(['b']), edges)].sort()).toEqual(['c', 'd']);
  });
});
