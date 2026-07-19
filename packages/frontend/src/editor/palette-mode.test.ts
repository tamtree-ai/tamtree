import { describe, expect, it } from 'vitest';

import {
  AGENT_SECTION_ANCHORS,
  crewLeadAgentId,
  crewLeadNode,
  groupByCategory,
  paletteEntries,
  type PaletteActionItem,
  type PaletteItem,
  type PaletteLinkItem,
  type PaletteNodeItem,
} from './palette-mode';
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

const AGENT = manifest({
  name: 'tamtree.agent',
  display_name: 'Agent',
  category: 'AI',
  kind: 'ai_root',
});
const CATALOG = [
  manifest({ name: 'tamtree.http_request', display_name: 'HTTP Request', category: 'Apps' }),
  manifest({ name: 'tamtree.if', display_name: 'If', category: 'Logic' }),
  manifest({ name: 'tamtree.wait', display_name: 'Wait', category: 'Logic' }),
  manifest({
    name: 'tamtree.webhook_trigger',
    display_name: 'Webhook',
    category: 'Triggers',
    kind: 'trigger',
  }),
  AGENT,
];
const MANIFESTS = new Map(CATALOG.map((entry) => [entry.name, entry]));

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

const nodeItems = (items: PaletteItem[]) =>
  items.filter((i): i is PaletteNodeItem => i.itemKind === 'node');
const linkItems = (items: PaletteItem[]) =>
  items.filter((i): i is PaletteLinkItem => i.itemKind === 'link');
const actionItems = (items: PaletteItem[]) =>
  items.filter((i): i is PaletteActionItem => i.itemKind === 'action');

describe('paletteEntries — pipeline parity (IC3)', () => {
  it('reproduces groupByCategory exactly, item for item', () => {
    const sections = paletteEntries('pipeline', MANIFESTS, def({ flow_type: 'pipeline' }));
    const asGroups = sections.map((section) => [
      section.title,
      nodeItems(section.items).map((item) => item.manifest),
    ]);
    expect(asGroups).toEqual(groupByCategory(MANIFESTS.values()));
  });

  it('threads the search query through, same as the grouping', () => {
    const sections = paletteEntries('pipeline', MANIFESTS, def({ flow_type: 'pipeline' }), 'HTTP');
    expect(sections).toHaveLength(1);
    expect(sections[0].title).toBe('Apps');
  });

  it('never disables a pipeline item', () => {
    const sections = paletteEntries('pipeline', MANIFESTS, def({ flow_type: 'pipeline' }));
    for (const section of sections) {
      for (const item of nodeItems(section.items)) expect(item.disabled).toBe(false);
    }
  });
});

describe('paletteEntries — crew mode', () => {
  it('offers only the lead Agent and attach links — no trigger/action manifests', () => {
    const sections = paletteEntries('crew', MANIFESTS, def());
    expect(sections.map((s) => s.key)).toEqual(['lead', 'attach', 'members']);

    const lead = sections[0];
    const leadNodes = nodeItems(lead.items);
    expect(leadNodes).toHaveLength(1);
    expect(leadNodes[0].manifest.name).toBe('tamtree.agent');

    // no pipeline manifests leaked into any crew section
    const allNodeNames = sections.flatMap((s) => nodeItems(s.items).map((i) => i.manifest.name));
    expect(allNodeNames).toEqual(['tamtree.agent']);
  });

  it('enables the lead when the crew has none, disables it once one exists', () => {
    const empty = nodeItems(paletteEntries('crew', MANIFESTS, def())[0].items)[0];
    expect(empty.disabled).toBe(false);

    const withLead = def({ nodes: [node({ id: 'lead', type: 'tamtree.agent' })] });
    const taken = nodeItems(paletteEntries('crew', MANIFESTS, withLead)[0].items)[0];
    expect(taken.disabled).toBe(true);
    expect(taken.disabledReason).toBe('this crew already has a lead');
  });

  it('disables attach links until an agent is picked, then points them at its sections', () => {
    const noAgent = linkItems(
      paletteEntries('crew', MANIFESTS, def({ nodes: [node({ id: 'lead', type: 'tamtree.agent' })] }))[1]
        .items,
    );
    expect(noAgent.map((l) => l.key)).toEqual([
      'model',
      'tools',
      'skills',
      'knowledge',
      'persona',
      'memory',
      'guardrails',
    ]);
    for (const link of noAgent) {
      expect(link.disabled).toBe(true);
      expect(link.href).toBeNull();
      expect(link.disabledReason).toBe('pick an agent first');
    }

    const withAgent = def({
      nodes: [node({ id: 'lead', type: 'tamtree.agent', params: { agent_id: 'ag-1' } })],
    });
    const links = linkItems(paletteEntries('crew', MANIFESTS, withAgent)[1].items);
    const tools = links.find((l) => l.key === 'tools')!;
    expect(tools.disabled).toBe(false);
    expect(tools.href).toBe(`/agents/ag-1#${AGENT_SECTION_ANCHORS.tools}`);
  });

  it('filters attach links by label on search', () => {
    const withAgent = def({
      nodes: [node({ id: 'lead', type: 'tamtree.agent', params: { agent_id: 'ag-1' } })],
    });
    const sections = paletteEntries('crew', MANIFESTS, withAgent, 'tool');
    const attach = sections.find((s) => s.key === 'attach');
    expect(attach).toBeDefined();
    expect(linkItems(attach!.items).map((l) => l.key)).toEqual(['tools']);
  });

  it('offers an Add member action, disabled until a lead exists (Task 2.2)', () => {
    const members = paletteEntries('crew', MANIFESTS, def()).find((s) => s.key === 'members');
    const addNoLead = actionItems(members!.items)[0];
    expect(addNoLead).toMatchObject({ action: 'add-member', disabled: true });
    expect(addNoLead.disabledReason).toBe('add the lead agent first');

    const withLead = def({ nodes: [node({ id: 'lead', type: 'tamtree.agent' })] });
    const addWithLead = actionItems(
      paletteEntries('crew', MANIFESTS, withLead).find((s) => s.key === 'members')!.items,
    )[0];
    expect(addWithLead.disabled).toBe(false);
  });
});

describe('crew lead helpers', () => {
  it('finds the lead node and its referenced agent id', () => {
    expect(crewLeadNode(def())).toBeNull();
    expect(crewLeadAgentId(def())).toBeNull();

    const withAgent = def({
      nodes: [node({ id: 'lead', type: 'tamtree.agent', params: { agent_id: 'ag-9' } })],
    });
    expect(crewLeadNode(withAgent)?.id).toBe('lead');
    expect(crewLeadAgentId(withAgent)).toBe('ag-9');
  });

  it('treats a blank agent_id as unset', () => {
    const blank = def({
      nodes: [node({ id: 'lead', type: 'tamtree.agent', params: { agent_id: '  ' } })],
    });
    expect(crewLeadAgentId(blank)).toBeNull();
  });
});
