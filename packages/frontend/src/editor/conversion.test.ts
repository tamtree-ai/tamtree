import { describe, expect, it } from 'vitest';

import {
  conversionEligibility,
  crewFromPipelineDefinition,
  oppositeKind,
  pipelineFromCrewDefinition,
  pipelineRunnerAgent,
} from './conversion';
import type { FlowDefinition, NodeInstance, NodeManifest } from './types';

const SETTINGS: NodeInstance['settings'] = {
  retry_on_fail: false,
  max_retries: 0,
  on_error: 'stop',
  timeout_s: null,
};

function node(id: string, type: string, params: Record<string, unknown> = {}): NodeInstance {
  return {
    id,
    type,
    type_version: 1,
    params,
    position: [0, 0],
    settings: SETTINGS,
    credentials: {},
  };
}

function def(overrides: Partial<FlowDefinition>): FlowDefinition {
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes: [],
    connections: [],
    nodes_in_order: [],
    ...overrides,
  };
}

const TRIGGER = 'tamtree.manual_trigger';
const AGENT = 'tamtree.agent';

describe('conversionEligibility', () => {
  it('treats an empty flow of either type as trivial', () => {
    expect(conversionEligibility(def({ flow_type: 'pipeline' }))).toBe('trivial');
    expect(conversionEligibility(def({ flow_type: 'crew' }))).toBe('trivial');
  });

  it('treats the lone starter node as trivial (pipeline trigger / crew agent)', () => {
    const pipeline = def({ flow_type: 'pipeline', nodes: [node('t1', TRIGGER)] });
    const crew = def({ flow_type: 'crew', nodes: [node('a1', AGENT, { members: [] })] });
    expect(conversionEligibility(pipeline)).toBe('trivial');
    expect(conversionEligibility(crew)).toBe('trivial');
  });

  it('keeps a moved-but-untouched starter trivial (position is not examined)', () => {
    const moved = { ...node('t1', TRIGGER), position: [640, 320] as [number, number] };
    expect(conversionEligibility(def({ nodes: [moved] }))).toBe('trivial');
  });

  it('keeps a crew whose lead has an agent chosen but no members trivial', () => {
    // A picked lead is a registry reference that survives the switch, not work.
    const crew = def({ flow_type: 'crew', nodes: [node('a1', AGENT, { agent_id: 'ag_1' })] });
    expect(conversionEligibility(crew)).toBe('trivial');
  });

  it('makes a crew with inline members compose_only (members are authored work)', () => {
    const crew = def({
      flow_type: 'crew',
      nodes: [node('a1', AGENT, { members: [{ name: 'Researcher' }] })],
    });
    expect(conversionEligibility(crew)).toBe('compose_only');
  });

  it('is compose_only when the lone node is not the type starter', () => {
    const wrong = def({ flow_type: 'pipeline', nodes: [node('x1', 'tamtree.set')] });
    expect(conversionEligibility(wrong)).toBe('compose_only');
  });

  it('is compose_only with more than one node', () => {
    const populated = def({ nodes: [node('t1', TRIGGER), node('s1', 'tamtree.set')] });
    expect(conversionEligibility(populated)).toBe('compose_only');
  });

  it('is compose_only when a starter node carries a connection', () => {
    const connected = def({
      nodes: [node('t1', TRIGGER)],
      connections: [{ from_node: 't1', from_port: 'main', to_node: 't1', to_port: 'main' }],
    });
    expect(conversionEligibility(connected)).toBe('compose_only');
  });
});

describe('oppositeKind', () => {
  it('flips the kind', () => {
    expect(oppositeKind('pipeline')).toBe('crew');
    expect(oppositeKind('crew')).toBe('pipeline');
  });
});

describe('pipelineFromCrewDefinition', () => {
  const manifest = (name: string): NodeManifest =>
    ({
      name,
      display_name: name,
      description: '',
      category: 'Core',
      kind: name === TRIGGER ? 'trigger' : 'action',
      inputs: name === TRIGGER ? [] : [{ name: 'main' }],
      outputs: [{ name: 'main' }],
      params: [],
    }) as unknown as NodeManifest;

  const manifests = new Map<string, NodeManifest>([
    [TRIGGER, manifest(TRIGGER)],
    ['tamtree.crew', manifest('tamtree.crew')],
  ]);

  it('builds a pipeline that runs the crew as a connected step', () => {
    const built = pipelineFromCrewDefinition('crew-9', manifests);
    expect(built).not.toBeNull();
    const d = built!;
    expect(d.flow_type).toBe('pipeline');
    expect(d.nodes).toHaveLength(2);

    const trigger = d.nodes.find((n) => n.type === TRIGGER)!;
    const crew = d.nodes.find((n) => n.type === 'tamtree.crew')!;
    expect(crew.params.crew_flow_id).toBe('crew-9');
    expect(d.connections).toEqual([
      { from_node: trigger.id, from_port: 'main', to_node: crew.id, to_port: 'main' },
    ]);
    expect(d.nodes_in_order).toEqual([trigger.id, crew.id]);
  });

  it('returns null when the required manifests are missing', () => {
    expect(pipelineFromCrewDefinition('crew-9', new Map())).toBeNull();
  });
});

describe('pipelineRunnerAgent', () => {
  it('names the pipeline and its id for the run_pipeline tool', () => {
    const agent = pipelineRunnerAgent('Daily triage', 'flow-7');
    expect(agent.name).toBe('Daily triage runner');
    expect(agent.instructions).toContain('flow-7');
    expect(agent.instructions).toContain('run_pipeline');
    expect(agent.instructions).toContain('Daily triage');
  });
});

describe('crewFromPipelineDefinition', () => {
  const agentManifest = {
    name: AGENT,
    display_name: 'Agent',
    description: '',
    category: 'Core',
    kind: 'action',
    inputs: [{ name: 'main' }],
    outputs: [{ name: 'main' }],
    params: [{ name: 'members', label: 'Members', type: 'json', default: [] }],
  } as unknown as NodeManifest;

  it('builds a lone-lead crew pointed at the given agent', () => {
    const built = crewFromPipelineDefinition('ag_42', new Map([[AGENT, agentManifest]]));
    expect(built).not.toBeNull();
    const d = built!;
    expect(d.flow_type).toBe('crew');
    expect(d.nodes).toHaveLength(1);
    expect(d.nodes[0].type).toBe(AGENT);
    expect(d.nodes[0].params.agent_id).toBe('ag_42');
    expect(d.connections).toEqual([]);
  });

  it('returns null without the Agent manifest', () => {
    expect(crewFromPipelineDefinition('ag_42', new Map())).toBeNull();
  });
});
