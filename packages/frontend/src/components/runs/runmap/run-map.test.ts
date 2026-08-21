import { describe, expect, it } from 'vitest';

import {
  cardStateWord,
  connectorLabel,
  loopPasses,
  MAP_X_SCALE,
  runMapCards,
  runMapLinks,
  type RunMapInput,
} from './run-map';
import type { RunGraph } from '../../../editor/run-graph';
import type { NodeInstance } from '../../../editor/types';

const node = (id: string, x: number, y = 0): NodeInstance => ({
  id,
  type: 'tamtree.set',
  type_version: 1,
  params: {},
  position: [x, y],
  settings: { retry_on_fail: false, max_retries: 0, on_error: 'stop', timeout_s: null },
  credentials: {},
});

const link = (from: string, to: string, port = 'main') => ({
  from_node: from,
  from_port: port,
  to_node: to,
  to_port: 'main',
});

function input(graph: RunGraph, overrides: Partial<RunMapInput> = {}): RunMapInput {
  return {
    definition: {
      nodes: [node('start', 0), node('gate', 200), node('pay', 400, -80), node('decline', 400, 80)],
      connections: [link('start', 'gate'), link('gate', 'pay', 'true'), link('gate', 'decline', 'false')],
    },
    graph,
    nameOf: (id) => id[0].toUpperCase() + id.slice(1),
    ...overrides,
  };
}

const GRAPH: RunGraph = {
  nodes: { start: 'succeeded', gate: 'succeeded', pay: 'succeeded', decline: 'skipped' },
  edges: {
    'start.main->gate.main': { state: 'taken', count: 1 },
    'gate.true->pay.main': { state: 'taken', count: 1 },
    'gate.false->decline.main': { state: 'skipped', count: 0 },
  },
};

describe('connectorLabel', () => {
  it('says what crossed, and calls a measured nothing what it is', () => {
    expect(connectorLabel({ state: 'taken', count: 42 })).toEqual({
      label: '42 items',
      tone: 'taken',
    });
    // The most useful thing on a failed run's map: a decision, not a failure.
    expect(connectorLabel({ state: 'skipped', count: 0 })).toEqual({
      label: '0 items',
      tone: 'empty',
    });
  });

  it('pluralises only where it matters', () => {
    expect(connectorLabel({ state: 'taken', count: 1 }).label).toBe('1 item');
  });

  it('distinguishes “not yet” from a measured zero', () => {
    // Printing `0 items` over a connector nothing has reached yet is a claim
    // about a decision the flow has not made.
    expect(connectorLabel({ state: 'idle' })).toEqual({ label: 'not yet', tone: 'pending' });
    expect(connectorLabel({ state: 'blocked' })).toEqual({ label: 'not yet', tone: 'pending' });
  });

  it('says “items” without a number where a pre-count run carried some', () => {
    // `done` is run-graph's pre-S2 heuristic: the source finished and the
    // target started, with nothing to say how much.
    expect(connectorLabel({ state: 'done' })).toEqual({ label: 'items', tone: 'taken' });
  });
});

describe('runMapCards', () => {
  it('draws the position the author placed, not one it computed', () => {
    const cards = runMapCards(input(GRAPH));
    // `MAP_X_SCALE` stretches x and nothing else — see its note. Order,
    // alignment and columns all survive it; the arrangement is still the
    // author's, not one this module chose.
    expect(cards.map((card) => card.position)).toEqual([
      { x: 0, y: 0 },
      { x: 200 * MAP_X_SCALE, y: 0 },
      { x: 400 * MAP_X_SCALE, y: -80 },
      { x: 400 * MAP_X_SCALE, y: 80 },
    ]);
  });

  it('takes the run’s verdict per step from the graph, not from the definition', () => {
    const cards = runMapCards(input(GRAPH));
    expect(cards.find((card) => card.id === 'decline')?.state).toBe('skipped');
    // A step the graph says nothing about has not run, which is not the same
    // as one it says was skipped.
    const partial = runMapCards(input({ nodes: {}, edges: {} }));
    expect(partial.every((card) => card.state === 'idle')).toBe(true);
  });

  it('names every card the way the caller names a row', () => {
    expect(runMapCards(input(GRAPH)).map((card) => card.name)).toEqual([
      'Start',
      'Gate',
      'Pay',
      'Decline',
    ]);
  });
});

describe('runMapLinks', () => {
  it('carries the port only where it was a choice', () => {
    const links = runMapLinks(input(GRAPH));
    expect(links.map((edge) => edge.port)).toEqual([undefined, 'true', 'false']);
  });

  it('reads each connector’s verdict and count from the same graph the canvas paints from', () => {
    const links = runMapLinks(input(GRAPH));
    expect(links.map((edge) => `${edge.state}:${edge.label}`)).toEqual([
      'taken:1 item',
      'taken:1 item',
      'skipped:0 items',
    ]);
  });

  it('falls back to idle for a connector the graph never judged', () => {
    const links = runMapLinks(input({ nodes: {}, edges: {} }));
    expect(links.every((edge) => edge.state === 'idle' && edge.label === 'not yet')).toBe(true);
  });
});

describe('cardStateWord', () => {
  it('uses the run’s own words, so the map and the badge cannot drift', () => {
    expect(cardStateWord('succeeded', true)).toBe('Done');
    expect(cardStateWord('failed', true)).toBe('Failed');
    expect(cardStateWord('waiting', false)).toBe('Waiting for you');
    expect(cardStateWord('skipped', true)).toBe('Skipped');
  });

  it('reads an absence differently depending on whether the run is over', () => {
    // The same card: a promise while the run is going, a fact once it is not.
    expect(cardStateWord('idle', false)).toBe('Queued');
    expect(cardStateWord('idle', true)).toBe('Didn’t run');
    expect(cardStateWord('queued', false)).toBe('Queued');
  });
});

describe('loopPasses', () => {
  it('counts a loop’s passes from the tree that decided what a pass is', () => {
    const root = {
      children: [
        { kind: 'step', path: 'start' },
        { kind: 'loop', path: 'batch', children: [{}, {}, {}] },
      ],
    };
    expect(loopPasses(root)).toEqual(new Map([['batch', 3]]));
  });

  it('is empty for a run with no loop, and for no run at all', () => {
    expect(loopPasses({ children: [{ kind: 'step', path: 'start' }] }).size).toBe(0);
    expect(loopPasses(null).size).toBe(0);
  });
});
