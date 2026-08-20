import { EditorState } from '@codemirror/state';
import { CompletionContext } from '@codemirror/autocomplete';
import { describe, expect, it } from 'vitest';

import { codeCompletion, variableAccessor, variableCompletion } from './variable-completion';
import type { VariableSpec } from '../types';

const VARS: VariableSpec[] = [
  { name: 'retries', type: 'number', default: 3, description: 'Attempts left' },
  { name: 'last_seen', type: 'string' },
];

/** A completion context with the cursor at `|` in `doc`. */
function contextAt(doc: string, explicit = false): CompletionContext {
  const pos = doc.indexOf('|');
  const state = EditorState.create({ doc: doc.replace('|', ''), selection: { anchor: pos } });
  return new CompletionContext(state, pos, explicit);
}

describe('variableAccessor', () => {
  it('writes the bracket form, which survives names an identifier could not', () => {
    expect(variableAccessor('retries')).toBe('variables["retries"]');
    // The reason the bracket form is not negotiable: these are all legal names
    // in Flow settings and none of them work as `variables.name`.
    expect(variableAccessor('order id')).toBe('variables["order id"]');
    expect(variableAccessor('class')).toBe('variables["class"]');
    expect(variableAccessor('2fa')).toBe('variables["2fa"]');
  });

  it('escapes a quote in the name rather than emitting broken source', () => {
    expect(variableAccessor('say "hi"')).toBe('variables["say \\"hi\\""]');
  });
});

describe('variableCompletion', () => {
  const source = variableCompletion(VARS);

  it('offers every declared variable after an @', () => {
    const result = source(contextAt('total = @|'));
    expect(result?.options.map((option) => option.label)).toEqual(['retries', 'last_seen']);
  });

  it('replaces the @ and the partial name with the accessor', () => {
    const result = source(contextAt('total = @ret|'));
    // `from` is the @ itself, so accepting leaves no stray character behind —
    // the failure this pins is `@variables["retries"]`, which does not parse.
    expect(result?.from).toBe('total = '.length);
    expect(result?.options[0]?.apply).toBe('variables["retries"]');
  });

  it('declines in decorator position, where @ is Python', () => {
    expect(source(contextAt('@|'))).toBeNull();
    expect(source(contextAt('@dataclass|'))).toBeNull();
  });

  it('declines on an indented decorator too, not just column 1', () => {
    // The rule is "nothing but whitespace before it on this line", not "offset
    // zero" — a decorator inside a class body is indented and still a decorator.
    expect(source(contextAt('class A:\n    @|'))).toBeNull();
  });

  it('still offers after an @ that follows code on a decorator-ish line', () => {
    const result = source(contextAt('x = 1; y = @|'));
    expect(result?.options).toHaveLength(2);
  });

  it('says nothing where there is no @', () => {
    expect(source(contextAt('total = ret|'))).toBeNull();
  });

  it('says nothing for a flow with no variables, rather than an empty popup', () => {
    expect(variableCompletion([])(contextAt('total = @|'))).toBeNull();
    expect(variableCompletion(undefined)(contextAt('total = @|'))).toBeNull();
  });

  it('carries the type and the starting value onto the row', () => {
    const [retries, lastSeen] = source(contextAt('@x = @|'))!.options;
    expect(retries?.detail).toBe('number');
    expect(retries?.info).toBe('Attempts left · Starts as 3');
    // Declared with no default: the row says so rather than omitting the line,
    // because "unset" and "undeclared" are different facts.
    expect(lastSeen?.info).toBe('No starting value — this reads as null until something sets it.');
  });
});

describe('codeCompletion — all three bindings (B3)', () => {
  const source = codeCompletion({
    variables: VARS,
    inputs: ['api key'],
    itemFields: [{ path: 'email', chain: '["email"]', type: 'string', sample: 'ada@example.com' }],
  });

  it('offers the incoming items first, because that is the read on every step', () => {
    const result = source(contextAt('total = @|'));
    expect(result?.options.map((option) => option.label)).toEqual([
      'email',
      'api key',
      'retries',
      'last_seen',
    ]);
  });

  it('applies each binding’s own accessor, from the one speller', () => {
    const applied = source(contextAt('@x = @|'))!.options.map((option) => option.apply);
    expect(applied).toEqual([
      'items[0]["email"]',
      'inputs["api key"]',
      'variables["retries"]',
      'variables["last_seen"]',
    ]);
  });

  it('sections them, because the three have different lifetimes', () => {
    const sections = source(contextAt('@x = @|'))!.options.map(
      (option) => (option.section as { name: string } | undefined)?.name,
    );
    // A reader who cannot see which is which reaches for a variable where they
    // meant a field, and gets a value that was correct on the *last* run.
    expect(sections).toEqual(['Incoming items', 'Inputs', 'Variables', 'Variables']);
  });

  it('still declines in decorator position, with two more groups behind it', () => {
    // The rule B2 made load-bearing does not get to weaken because the popup
    // grew: `@` at the start of a line is still Python.
    expect(source(contextAt('@|'))).toBeNull();
    expect(source(contextAt('class A:\n    @|'))).toBeNull();
  });

  it('says nothing when all three are empty, rather than an empty popup', () => {
    expect(codeCompletion({})(contextAt('total = @|'))).toBeNull();
    expect(
      codeCompletion({ variables: [], inputs: [], itemFields: [] })(contextAt('total = @|')),
    ).toBeNull();
  });

  it('offers the one group it has, which is the state a half-built flow is in', () => {
    const itemsOnly = codeCompletion({
      itemFields: [{ path: 'sku', chain: '["sku"]' }],
    });
    expect(itemsOnly(contextAt('total = @|'))?.options).toHaveLength(1);
  });
});
