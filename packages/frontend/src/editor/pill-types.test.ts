import { describe, expect, it } from 'vitest';

import { parseSegments } from './expression-pills';
import { fieldLookup, mismatchHint, stepSource } from './pill-types';
import type { ContractField, StepContract } from '../lib/flows';

function field(
  name: string,
  type: string,
  children: ContractField[] = [],
  expression = `["${name}"]`,
): ContractField {
  return { name, path: name, expression, type, required: false, sample: null, children };
}

function contract(fields: ContractField[]): StepContract {
  return {
    node_id: 'n1',
    port: 'main',
    provenance: 'declared',
    json_schema: {},
    fields,
    drift: [],
    sources: ['declared'],
    sample_source: null,
    run_id: null,
  };
}

const CONTRACTS: Record<string, StepContract | undefined> = {
  n1: contract([
    field('total', 'number'),
    field('email', 'string'),
    field('tag', 'any'),
    field('flexible', 'integer | string'),
    field('customer', 'object', [
      { ...field('name', 'string'), path: 'customer.name', expression: '["customer"]["name"]' },
    ]),
  ]),
};

const NAMES = { n1: 'Webhook' };

function hint(
  value: string,
  paramType?: string,
  contracts: Record<string, StepContract | undefined> = CONTRACTS,
) {
  return mismatchHint(parseSegments(value), fieldLookup(contracts), paramType, NAMES);
}

describe('fieldLookup', () => {
  it('finds nested paths by their expression', () => {
    const lookup = fieldLookup(CONTRACTS);
    expect(lookup(stepSource('n1'), '["customer"]["name"]')).toEqual({
      known: true,
      type: 'string',
      path: 'customer.name',
    });
  });

  it('says nothing at all about a step with no contract', () => {
    // Distinct from "the field is not there": before a contract arrives, an
    // editor that flagged every pill as wrong would be lying with confidence.
    expect(fieldLookup({})(stepSource('n1'), '["total"]')).toBeUndefined();
    expect(fieldLookup({ n1: undefined })(stepSource('n1'), '["total"]')).toBeUndefined();
  });

  it('reports a field the contract does not mention', () => {
    expect(fieldLookup(CONTRACTS)(stepSource('n1'), '["nope"]')).toEqual({ known: false, path: '["nope"]' });
  });

  /* P2b — the lookup is source-shaped, and contracts describe step outputs and
     only those (D1(a): `step_contract.py` stays about steps). A non-step source
     gets the same answer as an unloaded contract: nothing, rather than a guess
     dressed as a fact. */
  it.each([{ kind: 'vars' }, { kind: 'trigger-payload' }] as const)(
    'says nothing about a $kind source rather than calling its fields unknown',
    (source) => {
      expect(fieldLookup(CONTRACTS)(source, "['retries']")).toBeUndefined();
    },
  );
});

describe('mismatchHint', () => {
  it('warns when the step does not produce the field', () => {
    expect(hint('{{ $node("n1").json["nope"] }}')).toMatch(/Webhook doesn’t produce nope/);
  });

  it('warns when a string feeds a number', () => {
    expect(hint('{{ $node("n1").json["email"] }}', 'number')).toBe(
      'email is string, and this field takes a number.',
    );
  });

  it('says nothing when the types line up', () => {
    expect(hint('{{ $node("n1").json["total"] }}', 'number')).toBeNull();
    expect(hint('{{ $node("n1").json["email"] }}', 'string')).toBeNull();
  });

  it('lets an unknown type through', () => {
    // `any` is what a null in the last run produces; refusing it would punish
    // the author for a payload that happened to be empty.
    expect(hint('{{ $node("n1").json["tag"] }}', 'number')).toBeNull();
  });

  it('lets a union through if any arm fits', () => {
    expect(hint('{{ $node("n1").json["flexible"] }}', 'number')).toBeNull();
  });

  it('says nothing about a value that is not exactly one reference', () => {
    // `Total: {{ … }}` is a string being built; the parts are stringified.
    expect(hint('Total: {{ $node("n1").json["email"] }}', 'number')).toBeNull();
    expect(hint('{{ $json["email"] }}', 'number')).toBeNull();
  });

  it('says nothing when no contract has arrived', () => {
    expect(hint('{{ $node("n1").json["email"] }}', 'number', {})).toBeNull();
  });
});
