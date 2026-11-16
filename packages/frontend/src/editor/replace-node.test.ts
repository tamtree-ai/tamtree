import type { Edge } from '@xyflow/react';
import { describe, expect, it } from 'vitest';

import type { CanvasNode } from './convert';
import { replaceEligibility, replaceNode } from './replace-node';
import type { NodeManifest, PortSpec } from './types';

const port = (name: string, type: PortSpec['type'] = 'main'): PortSpec => ({
  name,
  type,
  required: false,
});

function manifest(over: Partial<NodeManifest> = {}): NodeManifest {
  return {
    name: 'tamtree.set',
    display_name: 'Set Fields',
    description: '',
    category: 'Data',
    kind: 'action',
    inputs: [port('main')],
    outputs: [port('main')],
    params: [],
    ...over,
  };
}

const HTTP = manifest({
  name: 'tamtree.http_request',
  display_name: 'HTTP Request',
  params: [
    { name: 'url', label: 'URL', type: 'string' },
    { name: 'method', label: 'Method', type: 'options', options: [{ value: 'GET', label: 'GET' }] },
    { name: 'timeout', label: 'Timeout', type: 'number' },
  ],
  credentials: [{ type: 'http_basic' }],
});
const WEBHOOK_CALL = manifest({
  name: 'tamtree.webhook_call',
  display_name: 'Call webhook',
  params: [
    { name: 'url', label: 'URL', type: 'string' },
    { name: 'method', label: 'Method', type: 'options', options: [{ value: 'POST', label: 'POST' }] },
    { name: 'timeout', label: 'Timeout', type: 'string' },
  ],
  credentials: [{ type: 'http_basic' }],
});
const IF = manifest({
  name: 'tamtree.if',
  display_name: 'If',
  outputs: [port('true'), port('false')],
});
const TRIGGER = manifest({ name: 'tamtree.manual_trigger', kind: 'trigger', inputs: [] });

function node(id: string, m: NodeManifest, params: Record<string, unknown> = {}, x = 0): CanvasNode {
  return {
    id,
    type: 'tamtree',
    position: { x, y: 0 },
    data: {
      instance: {
        id,
        type: m.name,
        type_version: 1,
        params,
        position: [x, 0],
        settings: {} as never,
        credentials: {},
      },
      manifest: m,
      runStatus: 'idle',
    },
  };
}

const edge = (source: string, target: string, from = 'main', to = 'main'): Edge => ({
  id: `${source}.${from}->${target}.${to}`,
  source,
  sourceHandle: `out-${from}`,
  target,
  targetHandle: `in-${to}`,
  type: 'data',
});

const SET = manifest();

describe('replaceNode', () => {
  const nodes = () => [
    node('a', SET),
    { ...node('http_request_1', HTTP, { url: 'https://x', method: 'GET', timeout: 5 }, 260), selected: true },
    node('c', SET, { fields: { status: '{{ $node("http_request_1").json.status }}' } }, 520),
  ];
  const edges = () => [edge('a', 'http_request_1'), edge('http_request_1', 'c')];

  it('mints a fresh id of the new kind, in the same place, selected', () => {
    const result = replaceNode(nodes(), edges(), 'http_request_1', WEBHOOK_CALL)!;
    expect(result.newId).toBe('webhook_call_1');
    const replaced = result.nodes.find((n) => n.id === 'webhook_call_1')!;
    expect(replaced.position).toEqual({ x: 260, y: 0 });
    expect(replaced.selected).toBe(true);
    expect(replaced.data.instance.type).toBe('tamtree.webhook_call');
    expect(result.nodes.some((n) => n.id === 'http_request_1')).toBe(false);
  });

  it('moves main connections across', () => {
    const result = replaceNode(nodes(), edges(), 'http_request_1', WEBHOOK_CALL)!;
    expect(result.edges.map((e) => e.id).sort()).toEqual(
      ['a.main->webhook_call_1.main', 'webhook_call_1.main->c.main'].sort(),
    );
    expect(result.dropped).toEqual([]);
  });

  it('rewrites references in later steps and reports who read it', () => {
    const result = replaceNode(nodes(), edges(), 'http_request_1', WEBHOOK_CALL)!;
    const c = result.nodes.find((n) => n.id === 'c')!;
    const fields = c.data.instance.params.fields as Record<string, string>;
    expect(fields.status).toBe('{{ $node("webhook_call_1").json.status }}');
    expect(result.readers).toEqual(['c']);
  });

  it('carries params of the same name and type, and a choice only if still offered', () => {
    const result = replaceNode(nodes(), edges(), 'http_request_1', WEBHOOK_CALL)!;
    const params = result.nodes.find((n) => n.id === 'webhook_call_1')!.data.instance.params;
    expect(params.url).toBe('https://x');
    expect(params.method).toBeUndefined(); // GET is not one of POST
    expect(params.timeout).toBeUndefined(); // number → string is not the same field
  });

  it('carries credentials by type and settings whole', () => {
    const start = nodes();
    start[1].data.instance.credentials = { http_basic: 'cred_1', other: 'cred_2' };
    start[1].data.instance.settings = { retry_on_fail: true } as never;
    const result = replaceNode(start, edges(), 'http_request_1', WEBHOOK_CALL)!;
    const instance = result.nodes.find((n) => n.id === 'webhook_call_1')!.data.instance;
    expect(instance.credentials).toEqual({ http_basic: 'cred_1' });
    expect(instance.settings).toEqual({ retry_on_fail: true });
  });

  it('drops and reports a connection the new step has no port for', () => {
    const result = replaceNode(nodes(), edges(), 'http_request_1', IF)!;
    expect(result.edges.map((e) => e.id)).toEqual(['a.main->if_1.main']);
    expect(result.dropped).toEqual(['out main → c']);
  });

  it('moves an ai_* attachment to the only port of its type', () => {
    const agentA = manifest({ name: 'tamtree.agent', inputs: [port('main'), port('model', 'ai_model')] });
    const agentB = manifest({ name: 'tamtree.agent2', inputs: [port('main'), port('llm', 'ai_model')] });
    const result = replaceNode(
      [node('m', SET), node('agent_1', agentA)],
      [edge('m', 'agent_1', 'main', 'model')],
      'agent_1',
      agentB,
    )!;
    expect(result.edges.map((e) => e.targetHandle)).toEqual(['in-llm']);
  });

  it('returns null for a step that is not there', () => {
    expect(replaceNode(nodes(), edges(), 'nope', SET)).toBeNull();
  });
});

describe('replaceEligibility', () => {
  it('refuses a step with no input where one is fed', () => {
    const check = replaceEligibility([edge('a', 'b')], 'b');
    expect(check(TRIGGER)).toMatch(/can’t take input/);
    expect(check(SET)).toBeNull();
  });

  it('allows anything on an unfed step', () => {
    expect(replaceEligibility([edge('b', 'c')], 'b')(TRIGGER)).toBeNull();
  });
});
