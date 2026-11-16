import type { Edge } from '@xyflow/react';
import { describe, expect, it } from 'vitest';

import { bridgeEdges } from './delete-heal';

const edge = (source: string, target: string, from = 'main', to = 'main'): Edge => ({
  id: `${source}:${from}->${target}:${to}`,
  source,
  sourceHandle: `out-${from}`,
  target,
  targetHandle: `in-${to}`,
});

const pairs = (edges: Edge[]) =>
  edges.map((e) => `${e.source}.${e.sourceHandle}>${e.target}.${e.targetHandle}`);

describe('bridgeEdges', () => {
  it('joins the neighbours of a deleted middle step', () => {
    const result = bridgeEdges([edge('a', 'b'), edge('b', 'c')], new Set(['b']));
    expect(pairs(result)).toEqual(['a.out-main>c.in-main']);
    expect(result[0].type).toBe('data');
  });

  it('keeps the upstream branch port it was fed from', () => {
    const result = bridgeEdges([edge('if', 'b', 'true'), edge('b', 'c')], new Set(['b']));
    expect(pairs(result)).toEqual(['if.out-true>c.in-main']);
  });

  it('contracts a run of deleted steps to one bridge, in either order', () => {
    const edges = [edge('a', 'b'), edge('b', 'c'), edge('c', 'd')];
    expect(pairs(bridgeEdges(edges, new Set(['b', 'c'])))).toEqual(['a.out-main>d.in-main']);
    expect(pairs(bridgeEdges(edges, new Set(['c', 'b'])))).toEqual(['a.out-main>d.in-main']);
  });

  it('does not guess on a fan-in or a fan-out', () => {
    expect(bridgeEdges([edge('a', 'b'), edge('x', 'b'), edge('b', 'c')], new Set(['b']))).toEqual([]);
    expect(bridgeEdges([edge('a', 'b'), edge('b', 'c'), edge('b', 'd')], new Set(['b']))).toEqual([]);
  });

  it('does not bridge a step whose only way out is a branch port', () => {
    const edges = [edge('a', 'if'), edge('if', 'c', 'true')];
    expect(bridgeEdges(edges, new Set(['if']))).toEqual([]);
  });

  it('ignores error and ai_* connections when deciding', () => {
    const edges = [
      edge('a', 'b'),
      edge('b', 'c'),
      edge('b', 'handler', 'error'),
      edge('model', 'b', 'ai_model', 'ai_model'),
    ];
    expect(pairs(bridgeEdges(edges, new Set(['b'])))).toEqual(['a.out-main>c.in-main']);
  });

  it('does not duplicate a connection that already exists', () => {
    const edges = [edge('a', 'b'), edge('b', 'c'), edge('a', 'c')];
    expect(bridgeEdges(edges, new Set(['b']))).toEqual([]);
  });

  it('does not make a step connect to itself', () => {
    expect(bridgeEdges([edge('a', 'b'), edge('b', 'a')], new Set(['b']))).toEqual([]);
  });

  it('does nothing at the ends of a chain', () => {
    expect(bridgeEdges([edge('a', 'b')], new Set(['a']))).toEqual([]);
    expect(bridgeEdges([edge('a', 'b')], new Set(['b']))).toEqual([]);
  });
});
