/**
 * T3.14 — which `json`/`collection` params render as key/value rows, and what
 * one row is called in each.
 *
 * A table rather than a heuristic. "It looks like an object, so give it rows"
 * is wrong for half of them: Sort's `keys` and Switch's `cases` are *lists*,
 * a trigger's `input_schema` is a schema (and already has `SchemaBuilder`),
 * and a Code node's `packages` / `network_hosts` are bare name lists with no
 * expression in them. Only a name→value map whose value may be an expression
 * belongs here, and that set is small enough to name.
 *
 * Keyed by node type as well as param name, because `fields` means "the fields
 * to set" on Set and "the aggregations to compute" on Aggregate — the same word
 * for two different things, which is exactly why `alpha` is keyed this way in
 * `ParamPanel` too.
 */

import type { KvShape } from './key-value-rows';

export interface KeyValueParamSpec {
  shape: KvShape;
  /** What one pair is called, singular. Drives the placeholder, the count chip
   *  and the add button. */
  noun: string;
  /** The sentence an empty editor shows. */
  emptyHint?: string;
}

const PARAMS: Record<string, KeyValueParamSpec> = {
  // Set Fields — the canonical case: every value is a literal or a `{{ }}`
  // expression over an upstream step, and it was a raw JSON textarea.
  'tamtree.set:fields': {
    shape: 'map',
    noun: 'field',
    emptyHint: 'No fields yet — add one to set a value on every item.',
  },
  'tamtree.set_variable:assignments': {
    shape: 'map',
    noun: 'variable',
    emptyHint: 'No variables yet — add one to carry a value through the rest of the run.',
  },
  'tamtree.aggregate:fields': {
    shape: 'map',
    noun: 'aggregation',
    emptyHint:
      'No aggregations yet — add one, e.g. a “total” of {"field": "amount", "op": "sum"}.',
  },
  'tamtree.http_request:query': {
    shape: 'map',
    noun: 'parameter',
    emptyHint: 'No query parameters yet — add one to append it to the URL.',
  },
  'tamtree.http_request:headers': {
    shape: 'map',
    noun: 'header',
    emptyHint: 'No headers yet — add one to send it with the request.',
  },
  'tamtree.http_request:body': {
    shape: 'map',
    noun: 'field',
    emptyHint: 'No body fields yet — add one, or switch to JSON to paste a body you have.',
  },
  'tamtree.respond_to_webhook:body': {
    shape: 'map',
    noun: 'field',
    emptyHint: 'No body fields yet — add one, or switch to JSON to paste a body you have.',
  },
  'tamtree.respond_to_webhook:headers': {
    shape: 'map',
    noun: 'header',
    emptyHint: 'No extra headers yet — Content-Type is set for you unless you name it.',
  },
  'tamtree.save_asset:metadata': {
    shape: 'map',
    noun: 'detail',
    emptyHint: 'No extra details yet — add one to store it alongside the asset.',
  },
  // The Code node's inputs are a *collection* of `{key, value}` rows, and the
  // order is what the author reads back, so the stored shape stays a list.
  'tamtree.code:input_data': {
    shape: 'rows',
    noun: 'input',
    emptyHint: 'No inputs yet — add one to pass a named value into your code as `inputs`.',
  },
};

export function keyValueParam(nodeType: string, paramName: string): KeyValueParamSpec | null {
  return PARAMS[`${nodeType}:${paramName}`] ?? null;
}
