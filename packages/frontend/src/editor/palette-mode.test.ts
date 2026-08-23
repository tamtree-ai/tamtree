import { describe, expect, it } from 'vitest';

import { CATEGORY_ORDER, crewLeadNode, groupByCategory } from './palette-mode';
import type { FlowDefinition, NodeInstance, NodeManifest } from './types';

function manifest(overrides: Partial<NodeManifest> & { name: string }): NodeManifest {
  return {
    display_name: overrides.name,
    description: '',
    category: 'Core',
    kind: 'action',
    inputs: [],
    outputs: [],
    params: [],
    ...overrides,
  };
}

function node(overrides: Partial<NodeInstance> & { id: string; type: string }): NodeInstance {
  return {
    type_version: 1,
    params: {},
    position: [0, 0],
    settings: { retry_on_fail: false, max_retries: 3, on_error: 'stop', timeout_s: null },
    credentials: {},
    ...overrides,
  };
}

function def(overrides: Partial<FlowDefinition> = {}): FlowDefinition {
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'crew',
    nodes: [],
    connections: [],
    nodes_in_order: [],
    ...overrides,
  };
}

describe('groupByCategory — the taught category order (Task 2.4)', () => {
  /* One manifest per first-party category, deliberately fed in reverse order so
     an accidental "insertion order" or "alphabetical" implementation cannot
     pass. */
  const oneEach = [...CATEGORY_ORDER]
    .reverse()
    .map((category, index) => manifest({ name: `tamtree.n${index}`, category }));

  it('sections follow CATEGORY_ORDER, not the alphabet', () => {
    const order = groupByCategory(oneEach).map(([category]) => category);
    expect(order).toEqual([...CATEGORY_ORDER]);
    // The point of the phase: a new author meets Triggers first, not "AI".
    expect(order[0]).toBe('Triggers');
    expect(order).not.toEqual([...CATEGORY_ORDER].sort((a, b) => a.localeCompare(b)));
  });

  it('an unknown category sorts after every known one', () => {
    // A plugin (or a declarative node) can never displace a core section.
    const withPlugins = [
      manifest({ name: 'tamtree-acme.zap', category: 'Acme' }),
      manifest({ name: 'tamtree.custom', category: 'Custom' }),
      ...oneEach,
      manifest({ name: 'tamtree-byo.thing', category: 'Bring your own' }),
    ];
    const order = groupByCategory(withPlugins).map(([category]) => category);
    expect(order).toEqual([...CATEGORY_ORDER, 'Acme', 'Bring your own', 'Custom']);
  });
});

describe('crew lead helpers', () => {
  it('finds the lead node', () => {
    expect(crewLeadNode(def())).toBeNull();

    const withAgent = def({
      nodes: [node({ id: 'lead', type: 'tamtree.agent', params: { agent_id: 'ag-9' } })],
    });
    expect(crewLeadNode(withAgent)?.id).toBe('lead');
  });
});
