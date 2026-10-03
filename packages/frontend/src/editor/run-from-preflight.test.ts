import { describe, expect, it } from 'vitest';

import { missingDataReason, stepsMissingData } from './run-from-preflight';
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

describe('stepsMissingData', () => {
  it('never counts an unpinned trigger — it runs as part of the partial run', () => {
    expect(stepsMissingData('fetch', TYPES, MANIFESTS, EDGES, {})).toEqual([]);
  });

  it('names an unpinned action feeding the run, until it is pinned', () => {
    expect(stepsMissingData('call', TYPES, MANIFESTS, EDGES, {})).toEqual(['fetch']);
    expect(
      stepsMissingData('call', TYPES, MANIFESTS, EDGES, { fetch: [{ json: { id: 1 } }] }),
    ).toEqual([]);
  });

  it('treats an empty pin as no pin, as the server does', () => {
    expect(stepsMissingData('call', TYPES, MANIFESTS, EDGES, { fetch: [] })).toEqual(['fetch']);
  });

  it('ignores attachment edges — a model is not data the run waits on', () => {
    expect(stepsMissingData('call', TYPES, MANIFESTS, EDGES, {})).not.toContain('model');
  });

  it('includes sources feeding any downstream step, not only the start', () => {
    const types = new Map([...TYPES, ['side', 't.action']]);
    const edges = [...EDGES, edge('side', 'after')];
    expect(
      stepsMissingData('call', types, MANIFESTS, edges, { fetch: [{ json: {} }] }),
    ).toEqual(['side']);
  });
});

describe('missingDataReason', () => {
  it('says nothing when nothing is missing', () => {
    expect(missingDataReason([])).toBeUndefined();
  });

  it('names the step and the way out', () => {
    expect(missingDataReason(['fetch'])).toBe(
      'fetch has no data for this step yet. Run the whole workflow once, then open it and choose Pin output.',
    );
    expect(missingDataReason(['a', 'b'])).toMatch(/^a, b have no data .* open each one/);
  });
});
