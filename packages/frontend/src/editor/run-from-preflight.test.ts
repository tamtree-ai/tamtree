import { describe, expect, it } from 'vitest';

import { nodeRefs, runFirstNotice, stepsRunFirst } from './run-from-preflight';
import type { NodeManifest, PortSpec } from './types';

const port = (name: string, type: PortSpec['type'] = 'main'): PortSpec => ({
  name,
  type,
  required: false,
});

const manifest = (name: string, overrides: Partial<NodeManifest> = {}): NodeManifest => ({
  name,
  display_name: name,
  description: '',
  category: 'test',
  kind: 'action',
  inputs: [port('main')],
  outputs: [port('main')],
  params: [],
  ...overrides,
});

const MANIFESTS = new Map<string, NodeManifest>([
  ['t.trigger', manifest('t.trigger', { kind: 'trigger', inputs: [] })],
  ['t.action', manifest('t.action')],
  ['t.model', manifest('t.model', { kind: 'ai_sub', outputs: [port('ai_model', 'ai_model')] })],
]);

const edge = (source: string, target: string, sourcePort = 'main') => ({
  source,
  target,
  sourceHandle: `out-${sourcePort}`,
});

// trigger → fetch → call → after, with a model attached to `call`.
const TYPES = new Map([
  ['trigger', 't.trigger'],
  ['fetch', 't.action'],
  ['call', 't.action'],
  ['after', 't.action'],
  ['model', 't.model'],
]);
const EDGES = [
  edge('trigger', 'fetch'),
  edge('fetch', 'call'),
  edge('call', 'after'),
  edge('model', 'call', 'ai_model'),
];
const PIN = [{ json: { id: 1 } }];

describe('stepsRunFirst', () => {
  it('runs an unpinned trigger first', () => {
    expect(stepsRunFirst('fetch', TYPES, MANIFESTS, EDGES, {})).toEqual(['trigger']);
  });

  it('walks back through every unpinned step, and stops at a pin', () => {
    expect(stepsRunFirst('call', TYPES, MANIFESTS, EDGES, {})).toEqual(['fetch', 'trigger']);
    expect(stepsRunFirst('call', TYPES, MANIFESTS, EDGES, { fetch: PIN })).toEqual([]);
    expect(stepsRunFirst('call', TYPES, MANIFESTS, EDGES, { trigger: PIN })).toEqual(['fetch']);
  });

  it('treats an empty pin as no pin, as the engine does', () => {
    expect(stepsRunFirst('call', TYPES, MANIFESTS, EDGES, { fetch: [], trigger: PIN })).toEqual([
      'fetch',
    ]);
  });

  it('ignores attachment edges — a model is not data the run waits on', () => {
    expect(stepsRunFirst('call', TYPES, MANIFESTS, EDGES, {})).not.toContain('model');
  });

  it('includes steps feeding any downstream step, not only the start', () => {
    const types = new Map([...TYPES, ['side', 't.action']]);
    const edges = [...EDGES, edge('side', 'after')];
    expect(stepsRunFirst('call', types, MANIFESTS, edges, { fetch: PIN })).toEqual(['side']);
  });

  it('follows a $node() reference past a pin, as the engine does', () => {
    const params = new Map([['call', { text: '{{ $node("trigger").json.id }}' }]]);
    expect(stepsRunFirst('call', TYPES, MANIFESTS, EDGES, { fetch: PIN }, params)).toEqual([
      'trigger',
    ]);
    expect(
      stepsRunFirst('call', TYPES, MANIFESTS, EDGES, { fetch: PIN, trigger: PIN }, params),
    ).toEqual([]);
  });

  it('ignores a reference into the run itself or to a missing step', () => {
    const params = new Map([['call', { v: "{{ $node('after').json }} {{ $node('ghost') }}" }]]);
    expect(stepsRunFirst('call', TYPES, MANIFESTS, EDGES, { fetch: PIN }, params)).toEqual([]);
  });
});

describe('nodeRefs', () => {
  it('finds every named step in nested params', () => {
    const params = { a: "{{ $node('if_1', 'true').json }}", rows: [{ b: '$node("set")' }], n: 1 };
    expect([...nodeRefs(params)].sort()).toEqual(['if_1', 'set']);
  });
});

describe('runFirstNotice', () => {
  it('says nothing when only a trigger runs first', () => {
    expect(runFirstNotice(['trigger'], TYPES, MANIFESTS)).toBeUndefined();
    expect(runFirstNotice([], TYPES, MANIFESTS)).toBeUndefined();
  });

  it('names the steps that run first, leaving the trigger out', () => {
    expect(runFirstNotice(['fetch', 'trigger'], TYPES, MANIFESTS)).toBe(
      'fetch has no data yet, so it runs first.',
    );
    const types = new Map([...TYPES, ['side', 't.action']]);
    expect(runFirstNotice(['fetch', 'side'], types, MANIFESTS)).toBe(
      'fetch, side have no data yet, so they run first.',
    );
  });
});
