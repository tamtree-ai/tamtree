import { describe, expect, it } from 'vitest';

import { starterGroups } from './starters';
import type { Connection, FlowDefinition, NodeInstance } from '../types';

function node(id: string, type: string): NodeInstance {
  return {
    id,
    type,
    type_version: 1,
    params: {},
    position: [0, 0],
    settings: {} as NodeInstance['settings'],
    credentials: {},
  };
}

function flow(nodes: NodeInstance[], connections: Connection[] = []): FlowDefinition {
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes,
    connections,
    nodes_in_order: nodes.map((item) => item.id),
  } as unknown as FlowDefinition;
}

const TRIGGER = node('trigger_1', 'tamtree.manual_trigger');
const HTTP = node('http_1', 'tamtree.http_request');
const CODE = node('code_1', 'tamtree.code');
const IF = node('if_1', 'tamtree.if');

const titles = (definition: FlowDefinition | null) =>
  starterGroups('pipeline', definition).map((group) => group.title);
const texts = (definition: FlowDefinition | null, title: string) =>
  starterGroups('pipeline', definition)
    .find((group) => group.title === title)
    ?.items.map((item) => item.text) ?? [];

describe('starterGroups', () => {
  it('offers only generation on a flow nobody has started', () => {
    // Offering "Change this flow" over a bare trigger is a heading with nothing
    // true under it.
    expect(titles(flow([TRIGGER]))).toEqual(['Start something']);
    expect(titles(null)).toEqual(['Start something']);
  });

  it('stops offering generation once the flow is real', () => {
    // The destructive one: "Build a flow that…" over somebody's finished
    // pipeline is an invitation to bury it.
    expect(titles(flow([TRIGGER, HTTP]))).toEqual(['Change this flow', 'Understand it']);
  });

  it('leads with error handling when nothing handles failure', () => {
    expect(texts(flow([TRIGGER, HTTP]), 'Change this flow')[0]).toContain('error handling');
  });

  it('drops the error-handling starter once an error branch exists', () => {
    const wired = flow(
      [TRIGGER, HTTP, CODE],
      [{ from_node: 'http_1', from_port: 'error', to_node: 'code_1', to_port: 'main' }],
    );

    expect(texts(wired, 'Change this flow').join(' ')).not.toContain('error handling');
  });

  it('offers a schedule while the only way to start the flow is by hand', () => {
    expect(texts(flow([TRIGGER, HTTP]), 'Change this flow').join(' ')).toContain('schedule');
    expect(texts(flow([HTTP, CODE]), 'Change this flow').join(' ')).not.toContain('schedule');
  });

  it('never leaves the change group empty', () => {
    // A flow that already handles failure and already has a real trigger: this
    // module has nothing specific left to say, and a heading over nothing is
    // worse than a generic suggestion.
    const covered = flow(
      [HTTP, CODE],
      [{ from_node: 'http_1', from_port: 'error', to_node: 'code_1', to_port: 'main' }],
    );

    expect(texts(covered, 'Change this flow')).toHaveLength(1);
  });

  it('asks about the branch a branching flow has, and the code a code flow has', () => {
    expect(texts(flow([TRIGGER, IF]), 'Understand it').join(' ')).toContain('condition is false');
    expect(texts(flow([TRIGGER, CODE]), 'Understand it').join(' ')).toContain('code step');
  });

  it('speaks about crews on a crew flow', () => {
    const crew = { ...flow([TRIGGER, HTTP]), flow_type: 'crew' } as unknown as FlowDefinition;

    expect(starterGroups('crew', crew).map((group) => group.title)).toEqual([
      'Change this crew',
      'Understand it',
    ]);
  });
});
