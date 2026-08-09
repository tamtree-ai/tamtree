import { describe, expect, it } from 'vitest';

import { parseTestInput, sampleFromSchema, triggerInputSchema } from './test-input';
import type { FlowDefinition, NodeManifest } from './types';

const manifest = (name: string, kind: NodeManifest['kind']): NodeManifest => ({
  name,
  display_name: name,
  description: '',
  category: 'Core',
  kind,
  inputs: [],
  outputs: [],
  params: [],
});

const manifests = new Map<string, NodeManifest>([
  ['tamtree.manual_trigger', manifest('tamtree.manual_trigger', 'trigger')],
  ['tamtree.set', manifest('tamtree.set', 'action')],
]);

const definition = (triggerParams: Record<string, unknown>): FlowDefinition =>
  ({
    flow_type: 'pipeline',
    nodes: [
      {
        id: 'start',
        type: 'tamtree.manual_trigger',
        params: triggerParams,
        position: [0, 0],
      },
      { id: 'greet', type: 'tamtree.set', params: {}, position: [1, 0] },
    ],
    connections: [],
  }) as unknown as FlowDefinition;

describe('parseTestInput', () => {
  it('reads a JSON object as the payload', () => {
    expect(parseTestInput('{"topic": "the water cycle"}')).toEqual({
      ok: true,
      value: { topic: 'the water cycle' },
    });
  });

  it('treats empty text as no payload rather than an error', () => {
    expect(parseTestInput('   ')).toEqual({ ok: true, value: undefined });
  });

  it('names broken JSON instead of sending it', () => {
    const parsed = parseTestInput('{"topic":');
    expect(parsed.ok).toBe(false);
  });

  it.each([
    ['a list', '[{"topic": "x"}]'],
    ['a string', '"topic"'],
    ['null', 'null'],
  ])('refuses %s — the payload is one object', (_label, text) => {
    const parsed = parseTestInput(text);
    expect(parsed.ok).toBe(false);
    if (!parsed.ok) expect(parsed.problem).toMatch(/JSON object/i);
  });
});

describe('triggerInputSchema', () => {
  it('reads the schema off whichever node is the trigger', () => {
    const schema = { type: 'object', properties: { topic: { type: 'string' } } };
    expect(triggerInputSchema(definition({ input_schema: schema }), manifests)).toEqual(schema);
  });

  it('is undefined when the trigger declares nothing', () => {
    expect(triggerInputSchema(definition({}), manifests)).toBeUndefined();
  });

  it('is undefined for a flow with no trigger at all', () => {
    expect(triggerInputSchema(null, manifests)).toBeUndefined();
  });
});

describe('sampleFromSchema', () => {
  it('builds a skeleton from the declared fields, typed', () => {
    const sample = sampleFromSchema({
      type: 'object',
      properties: { topic: { type: 'string' }, scenes: { type: 'integer' }, loud: { type: 'boolean' } },
    });
    expect(JSON.parse(sample)).toEqual({ topic: '', scenes: 0, loud: false });
  });

  it('falls back to a generic example with no schema', () => {
    expect(JSON.parse(sampleFromSchema(undefined))).toEqual({ example: 'value' });
  });
});
