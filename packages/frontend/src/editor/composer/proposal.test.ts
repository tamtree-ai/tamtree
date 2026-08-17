import { describe, expect, it } from 'vitest';

import {
  changesBetween,
  compareGraphs,
  isEmptyOverlay,
  overlayChangeCount,
  proposalOverlay,
  typeLabel,
} from './proposal';
import {
  DEFAULT_NODE_SETTINGS,
  type Connection,
  type FlowDefinition,
  type NodeInstance,
} from '../types';

function node(id: string, overrides: Partial<NodeInstance> = {}): NodeInstance {
  return {
    id,
    type: 'tamtree.noop',
    type_version: 1,
    params: {},
    position: [0, 0],
    settings: DEFAULT_NODE_SETTINGS,
    credentials: {},
    ...overrides,
  };
}

function def(nodes: NodeInstance[], connections: Connection[] = []): FlowDefinition {
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes,
    connections,
    nodes_in_order: nodes.map((n) => n.id),
  };
}

const conn = (from: string, to: string, fromPort = 'main', toPort = 'main'): Connection => ({
  from_node: from,
  from_port: fromPort,
  to_node: to,
  to_port: toPort,
});

const titles = (changes: { title: string }[]) => changes.map((change) => change.title);

describe('changesBetween', () => {
  it('names a step by its type when it has no name of its own', () => {
    // Most steps do not: `tamtree.set` declares `fields` and `keep_only_set`,
    // and a row reading "Edit tamtree.set" is what this exists to prevent.
    const base = def([node('a', { type: 'tamtree.set', params: { fields: {} } })]);
    const proposed = def([node('a', { type: 'tamtree.set', params: { fields: { ok: 1 } } })]);
    const [change] = changesBetween(base, proposed, (type) =>
      type === 'tamtree.set' ? 'Set Fields' : undefined,
    );
    expect(change?.title).toBe('Edit Set Fields');
  });

  it('does not print the type twice when it is already the title', () => {
    const proposed = def([node('a', { type: 'tamtree.noop' })]);
    const [change] = changesBetween(def([]), proposed);
    expect(change?.title).toBe('Add Noop');
    expect(change?.detail).toBeNull();
  });

  it('reads adds, edits and removes in the order a person reviews them', () => {
    const base = def(
      [
        node('start', { params: { name: 'Start' } }),
        node('old', { params: { name: 'Old step' } }),
        node('keep', { params: { name: 'Keep', limit: 1 } }),
      ],
      [conn('start', 'keep')],
    );
    const proposed = def(
      [
        node('start', { params: { name: 'Start' } }),
        node('keep', { params: { name: 'Keep', limit: 5 } }),
        node('fetch', { type: 'tamtree.http_request', params: { name: 'Fetch feed' } }),
      ],
      [conn('start', 'fetch'), conn('fetch', 'keep')],
    );

    expect(titles(changesBetween(base, proposed))).toEqual([
      'Add Fetch feed',
      'Edit Keep',
      'Remove Old step',
      'Connect Fetch feed → Keep',
      'Connect Start → Fetch feed',
      'Disconnect Start → Keep',
    ]);
  });

  it('names the params that moved, and the type when the step changed kind', () => {
    const base = def([node('a', { params: { name: 'A', url: 'x', method: 'GET' } })]);
    const proposed = def([
      node('a', {
        type: 'tamtree.http_request',
        params: { name: 'A', url: 'y', method: 'POST', body: '{}' },
      }),
    ]);
    expect(changesBetween(base, proposed)[0]?.detail).toBe(
      'type → Http Request · body, method and url',
    );
  });

  it('caps a rewritten step’s param list rather than printing every key', () => {
    const base = def([node('a', { params: { one: 1, two: 2, three: 3, four: 4, five: 5 } })]);
    const proposed = def([node('a', { params: { one: 9, two: 9, three: 9, four: 9, five: 9 } })]);
    expect(changesBetween(base, proposed)[0]?.detail).toBe('five, four and one +2 more');
  });

  it('prefers a real manifest name over the de-slugged type', () => {
    const base = def([]);
    const proposed = def([node('a', { type: 'acme.widget', params: { name: 'Widget' } })]);
    const [change] = changesBetween(base, proposed, (type) =>
      type === 'acme.widget' ? 'ACME Widget' : undefined,
    );
    expect(change?.detail).toBe('ACME Widget');
  });

  it('names a non-main port, and stays quiet about main → main', () => {
    const base = def([node('gate'), node('handler')]);
    const proposed = def([node('gate'), node('handler')], [conn('gate', 'handler', 'false')]);
    expect(changesBetween(base, proposed)[0]?.detail).toBe('from false');
  });

  it('reports a settings change diff.ts has never described', () => {
    const base = def([node('a')]);
    const proposed = { ...def([node('a')]), settings: { error_flow_id: 'flow-9' } } as FlowDefinition;
    expect(titles(changesBetween(base, proposed))).toEqual(['Change flow settings']);
  });

  it('does not read an absent settings block as a proposal to clear it', () => {
    // The worker's definition routinely omits both, and the stored draft
    // routinely has them: read as a change, that put two phantom rows on
    // every proposal — caught in the browser, on a flow whose settings the
    // turn had never so much as mentioned.
    const base = { ...def([node('a')]), settings: { error_flow_id: 'flow-9' }, variables: [] } as FlowDefinition;
    expect(changesBetween(base, def([node('a')]))).toEqual([]);
  });

  it('is empty when the turn changed nothing', () => {
    const base = def([node('a', { params: { x: 1 } })], [conn('a', 'a')]);
    expect(changesBetween(base, { ...base })).toEqual([]);
  });

  it('ignores the layout every turn re-runs', () => {
    const base = def([node('a', { position: [0, 0] })]);
    const proposed = def([node('a', { position: [400, 120] })]);
    expect(changesBetween(base, proposed)).toEqual([]);
  });

  it('marks a row as a ghost only when its target is not on the canvas', () => {
    const base = def([node('start')]);
    const proposed = def([node('start'), node('new')], [conn('start', 'new')]);
    const byId = new Map(changesBetween(base, proposed).map((c) => [c.id, c]));
    expect(byId.get('add:new')?.ghost).toBe(true);
    // The edge lands on an existing step, so the click has a real tile to open.
    expect(byId.get('connect:start.main->new.main')?.ghost).toBe(false);
  });

  it('carries both endpoints on a wiring row, so hover can light them together', () => {
    const base = def([node('a'), node('b')]);
    const proposed = def([node('a'), node('b')], [conn('a', 'b')]);
    expect(changesBetween(base, proposed)[0]?.nodeIds).toEqual(['a', 'b']);
  });
});

describe('proposalOverlay', () => {
  const base = def(
    [node('start'), node('doomed'), node('tweaked', { params: { limit: 1 } })],
    [conn('start', 'doomed')],
  );
  const proposed = def(
    [node('start'), node('tweaked', { params: { limit: 9 } }), node('fresh')],
    [conn('start', 'fresh'), conn('fresh', 'tweaked')],
  );

  it('marks each tile with what the proposal does to it', () => {
    const overlay = proposalOverlay(base.nodes, base.connections, proposed);
    expect(Object.fromEntries(overlay.nodes)).toEqual({
      fresh: 'added',
      tweaked: 'edited',
      doomed: 'removed',
    });
    expect(overlay.ghostNodes.map((n) => n.id)).toEqual(['fresh']);
  });

  it('marks the wiring both ways, keyed the way the canvas keys its edges', () => {
    const overlay = proposalOverlay(base.nodes, base.connections, proposed);
    expect(Object.fromEntries(overlay.edges)).toEqual({
      'start.main->fresh.main': 'added',
      'fresh.main->tweaked.main': 'added',
      'start.main->doomed.main': 'removed',
    });
  });

  it('draws no edge to a step neither side has — a malformed proposal', () => {
    const dangling = def([node('fresh')], [conn('nowhere', 'fresh')]);
    const overlay = proposalOverlay([], [], dangling);
    expect(overlay.edges.get('nowhere.main->fresh.main')).toBe('added');
    // Marked (the count is honest) but not drawn: React Flow would drop an edge
    // with a missing endpoint anyway, silently.
    expect(overlay.ghostEdges).toEqual([]);
  });

  it('re-reads the live graph: a node deleted under the proposal stops being marked', () => {
    const live = base.nodes.filter((n) => n.id !== 'doomed');
    const overlay = proposalOverlay(live, [], proposed);
    expect(overlay.nodes.has('doomed')).toBe(false);
  });

  it('a step deleted under the proposal becomes a step the proposal adds back', () => {
    // Not a special case — the same comparison, re-read against a graph that no
    // longer has `start`. The ghost is the honest drawing of "applying this puts
    // it back", which is exactly what Apply would do.
    const live = base.nodes.filter((n) => n.id !== 'start');
    const overlay = proposalOverlay(live, [], proposed);
    expect(overlay.nodes.get('start')).toBe('added');
    expect(overlay.ghostNodes.map((n) => n.id).sort()).toEqual(['fresh', 'start']);
  });

  it('counts what the canvas cannot draw, so the bar and the card agree', () => {
    const withSettings = { ...proposed, settings: { error_flow_id: 'flow-4' } } as FlowDefinition;
    const overlay = proposalOverlay(base.nodes, base.connections, withSettings, {
      settings: { error_flow_id: null },
    });
    expect(overlay.extras).toEqual(['settings']);
    expect(overlayChangeCount(overlay)).toBe(
      changesBetween({ ...base, settings: { error_flow_id: null } } as FlowDefinition, withSettings)
        .length,
    );
  });

  it('is empty when the live graph already matches the proposal', () => {
    expect(isEmptyOverlay(proposalOverlay(proposed.nodes, proposed.connections, proposed))).toBe(
      true,
    );
  });
});

describe('compareGraphs', () => {
  it('is the one comparison both consumers see — same counts, same ids', () => {
    const base = def([node('a'), node('gone')], [conn('a', 'gone')]);
    const proposed = def([node('a'), node('new')], [conn('a', 'new')]);
    const comparison = compareGraphs(base, proposed);
    const overlay = proposalOverlay(base.nodes, base.connections, proposed);
    const changes = changesBetween(base, proposed);
    expect(comparison.added.length + comparison.removed.length).toBe(overlay.nodes.size);
    expect(changes.length).toBe(overlay.nodes.size + overlay.edges.size);
  });
});

describe('typeLabel', () => {
  it('de-slugs a namespaced type', () => {
    expect(typeLabel('tamtree.http_request')).toBe('Http Request');
    expect(typeLabel('manual_trigger')).toBe('Manual Trigger');
  });
});
