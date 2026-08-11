/**
 * test-input — the trigger payload for a draft test run (§6.2).
 *
 * This is *run* state, not flow state: it is sent with one POST …/test-run and
 * never enters the draft definition. Sample data that should be saved with the
 * flow is `pinned_data`, which is a different feature with a different
 * lifetime (it survives a reload and is stripped at publish).
 *
 * The payload is one JSON object, matching what `/v1 …/run` accepts — the
 * engine wraps it as the trigger's single item, so `{{ $json['topic'] }}`
 * resolves in the editor exactly as it does on a triggered run.
 *
 * Pure, so the parse rules are unit-testable without the dialog.
 */

import type { FlowDefinition, NodeManifest } from './types';

export type TestInputParse =
  | { ok: true; value: Record<string, unknown> | undefined }
  | { ok: false; problem: string };

/**
 * Text from the payload box to something `startTestRun` can send. Empty means
 * "no payload" (the trigger emits its one empty item, the pre-existing
 * behaviour) rather than an error, so the box can be cleared.
 */
export function parseTestInput(text: string): TestInputParse {
  if (!text.trim()) return { ok: true, value: undefined };
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    return { ok: false, problem: 'This isn’t valid JSON yet.' };
  }
  // The server takes an object (one item). A list would be ambiguous — N items
  // or one list-shaped item? — and Split Out already covers fanning one out.
  if (parsed === null || typeof parsed !== 'object' || Array.isArray(parsed)) {
    return {
      ok: false,
      problem: 'The payload has to be a JSON object, like {"topic": "the water cycle"}.',
    };
  }
  return { ok: true, value: parsed as Record<string, unknown> };
}

/**
 * The `input_schema` the flow's trigger declares, if it declares one. The node
 * owns the payload's *shape*; the run control supplies its *value*. Returns
 * undefined for a flow with no trigger, or a trigger that left it blank.
 */
export function triggerInputSchema(
  definition: FlowDefinition | null | undefined,
  manifests: ReadonlyMap<string, NodeManifest>,
): Record<string, unknown> | undefined {
  const trigger = definition?.nodes.find((node) => manifests.get(node.type)?.kind === 'trigger');
  const schema = trigger?.params['input_schema'];
  if (schema === null || typeof schema !== 'object' || Array.isArray(schema)) return undefined;
  return schema as Record<string, unknown>;
}

/**
 * A starting point for the box, built from the trigger's declared fields: the
 * keys it promises, each with an empty value of the right type. An author fills
 * in values instead of remembering field names. Falls back to a one-key example
 * when the trigger declares nothing.
 */
export function sampleFromSchema(schema: Record<string, unknown> | undefined): string {
  const properties = schema?.['properties'];
  if (properties === null || typeof properties !== 'object' || Array.isArray(properties)) {
    return '{\n  "example": "value"\n}';
  }
  const sample: Record<string, unknown> = {};
  for (const [field, spec] of Object.entries(properties as Record<string, unknown>)) {
    sample[field] = emptyValueFor(spec);
  }
  if (Object.keys(sample).length === 0) return '{\n  "example": "value"\n}';
  return JSON.stringify(sample, null, 2);
}

function emptyValueFor(spec: unknown): unknown {
  const type =
    spec !== null && typeof spec === 'object' && !Array.isArray(spec)
      ? (spec as Record<string, unknown>)['type']
      : undefined;
  switch (type) {
    case 'number':
    case 'integer':
      return 0;
    case 'boolean':
      return false;
    case 'array':
      return [];
    case 'object':
      return {};
    default:
      return '';
  }
}
