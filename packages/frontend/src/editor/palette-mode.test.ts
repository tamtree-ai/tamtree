import { describe, expect, it } from 'vitest';

import {
  CATEGORY_ORDER,
  crewLeadNode,
  groupByCategory,
  paletteEntries,
  type PaletteActionItem,
  type PaletteItem,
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
const LLM_CHAT = manifest({
  name: 'tamtree.llm_chat',
  // Display-only rename (Task 2.3). The type key is untouched, which is the
  // whole point of it — everything else here keys on `tamtree.llm_chat`.
  display_name: 'Chat',
  category: 'AI',
  kind: 'ai_root',
});
/* The pipeline-facing agent tile (Phase 2): `ai_root` like the lead, but not a
   lead type — so the pipeline filter keeps it and crew mode never offers it. */
const AGENT_STEP = manifest({
  name: 'tamtree.agent_step',
  display_name: 'Agent step',
  description: 'Runs a reusable agent once — one input in, one reply out.',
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
  LLM_CHAT,
  AGENT_STEP,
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
const actionItems = (items: PaletteItem[]) =>
  items.filter((i): i is PaletteActionItem => i.itemKind === 'action');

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

describe('paletteEntries — pipeline parity (IC3)', () => {
  it('reproduces groupByCategory exactly, item for item, minus the crew lead', () => {
    const sections = paletteEntries('pipeline', MANIFESTS, def({ flow_type: 'pipeline' }));
    const asGroups = sections.map((section) => [
      section.title,
      nodeItems(section.items).map((item) => item.manifest),
    ]);
    const offered = CATALOG.filter((entry) => entry.name !== 'tamtree.agent');
    expect(asGroups).toEqual(groupByCategory(offered));
  });

  it('never offers the crew lead — it only runs inside a crew', () => {
    const sections = paletteEntries('pipeline', MANIFESTS, def({ flow_type: 'pipeline' }));
    const offered = sections.flatMap((section) =>
      nodeItems(section.items).map((item) => item.manifest.name),
    );
    expect(offered).not.toContain('tamtree.agent');
    // Other single-call ai_root tiles are untouched — the filter keys on the
    // lead *type*, not on the kind.
    expect(offered).toContain('tamtree.llm_chat');
  });

  it('offers the Agent step — the pipeline-facing way to run a reusable agent', () => {
    // The replacement for the lead tile this palette stopped offering: same
    // `agent_reference` picker, one call, no crew. It needs no palette code —
    // it simply is not a lead type — so this pins the outcome.
    const ai = paletteEntries('pipeline', MANIFESTS, def({ flow_type: 'pipeline' })).find(
      (section) => section.title === 'AI',
    );
    expect(nodeItems(ai!.items).map((item) => item.manifest.name)).toEqual([
      'tamtree.agent_step',
      'tamtree.llm_chat',
    ]);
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
  it('offers only the lead Agent and members — no trigger/action manifests', () => {
    const sections = paletteEntries('crew', MANIFESTS, def());
    // Task 3.2b: no "attach" section. Members, the defining crew feature, is now
    // the second (and last) section rather than sitting under seven link cards.
    expect(sections.map((s) => s.key)).toEqual(['lead', 'members']);

    const lead = sections[0];
    const leadNodes = nodeItems(lead.items);
    expect(leadNodes).toHaveLength(1);
    expect(leadNodes[0].manifest.name).toBe('tamtree.agent');

    // no pipeline manifests leaked into any crew section
    const allNodeNames = sections.flatMap((s) => nodeItems(s.items).map((i) => i.manifest.name));
    expect(allNodeNames).toEqual(['tamtree.agent']);
  });

  it('never offers the Agent step — a crew runs its lead, not steps', () => {
    // `crewSections` builds the lead section from `ai_root` manifests whose name
    // is a lead type, so the Agent step is excluded by construction and stays
    // excluded even when searched for by name (server-side, `_check_crew` flags
    // one pasted into a crew as a dead step).
    const sections = paletteEntries('crew', MANIFESTS, def());
    const offered = sections.flatMap((s) => nodeItems(s.items).map((i) => i.manifest.name));
    expect(offered).not.toContain('tamtree.agent_step');
    expect(paletteEntries('crew', MANIFESTS, def(), 'Agent step')).toEqual([]);
  });

  it('enables the lead when the crew has none, disables it once one exists', () => {
    const empty = nodeItems(paletteEntries('crew', MANIFESTS, def())[0].items)[0];
    expect(empty.disabled).toBe(false);

    const withLead = def({ nodes: [node({ id: 'lead', type: 'tamtree.agent' })] });
    const taken = nodeItems(paletteEntries('crew', MANIFESTS, withLead)[0].items)[0];
    expect(taken.disabled).toBe(true);
    expect(taken.disabledReason).toBe('this crew already has a lead');
  });

  it('offers nothing that navigates away from the flow (Task 3.2b)', () => {
    const withAgent = def({
      nodes: [node({ id: 'lead', type: 'tamtree.agent', params: { agent_id: 'ag-1' } })],
    });
    for (const section of paletteEntries('crew', MANIFESTS, withAgent)) {
      for (const item of section.items) {
        expect(['node', 'action']).toContain(item.itemKind);
      }
    }
  });

  it('no longer matches config labels on search — only real palette items', () => {
    const withAgent = def({
      nodes: [node({ id: 'lead', type: 'tamtree.agent', params: { agent_id: 'ag-1' } })],
    });
    // "tool" used to surface the Tools attach link; nothing in a crew palette
    // matches it now.
    expect(paletteEntries('crew', MANIFESTS, withAgent, 'tool')).toEqual([]);
    expect(
      paletteEntries('crew', MANIFESTS, withAgent, 'member').map((s) => s.key),
    ).toEqual(['members']);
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
  it('finds the lead node', () => {
    expect(crewLeadNode(def())).toBeNull();

    const withAgent = def({
      nodes: [node({ id: 'lead', type: 'tamtree.agent', params: { agent_id: 'ag-9' } })],
    });
    expect(crewLeadNode(withAgent)?.id).toBe('lead');
  });
});
