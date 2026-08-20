import { EditorState } from '@codemirror/state';
import { CompletionContext, type Completion } from '@codemirror/autocomplete';
import { describe, expect, it, vi } from 'vitest';

import {
  codeCompletion,
  itemFieldCompletion,
  variableAccessor,
  variableCompletion,
} from './variable-completion';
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

/** Runs a `codeCompletion` option's `apply` (always a function — see
 *  `applyPastAt`) against a mock view and returns the text it inserted, so
 *  tests can assert the spelled accessor without standing up a real
 *  `EditorView`. */
function appliedText(option: Completion, from: number, to: number): string {
  const dispatch = vi.fn();
  (option.apply as (view: unknown, completion: Completion, from: number, to: number) => void)(
    { dispatch } as unknown as never,
    option,
    from,
    to,
  );
  const call = dispatch.mock.calls[0]?.[0] as { changes: { insert: string } };
  return call.changes.insert;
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

  it('starts the completion range just past the @, not on it', () => {
    // CodeMirror slices `[from, to]` as *both* the replace range on accept
    // *and* the query it fuzzy-matches every option's label against. Starting
    // on the `@` itself makes that query `"@"` — which no field or variable
    // name ever contains, so CodeMirror silently discards every option before
    // it renders. Found live: the source returned real options and the popup
    // never appeared. `from` one past the `@` keeps the query to the partial
    // name alone, which narrows correctly and matches everything when empty.
    const result = source(contextAt('total = @ret|'));
    expect(result?.from).toBe('total = @'.length);
  });

  it('accepting still consumes the @ along with the partial name', () => {
    const result = source(contextAt('total = @ret|'));
    const apply = result?.options[0]?.apply;
    expect(typeof apply).toBe('function');
    const dispatch = vi.fn();
    const from = result!.from;
    const to = from + 'ret'.length;
    (apply as (view: unknown, completion: unknown, from: number, to: number) => void)(
      { dispatch } as unknown as never,
      result!.options[0]!,
      from,
      to,
    );
    // `apply` reaches one character before `from` to remove the `@` the
    // filter range deliberately excludes.
    expect(dispatch).toHaveBeenCalledWith(
      expect.objectContaining({
        changes: { from: from - 1, to, insert: 'variables["retries"]' },
      }),
    );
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
    const applied = source(contextAt('@x = @|'))!.options.map((option) => appliedText(option, 5, 5));
    expect(applied).toEqual([
      'items[0]["json"]["email"]',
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
    expect(sections).toEqual(['Incoming items', 'This step', 'Flow', 'Flow']);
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

describe('itemFieldCompletion — what is inside the items (B5 Phase 4)', () => {
  const FIELDS = [
    { path: 'email', chain: '["email"]', type: 'string', sample: 'ada@example.com' },
    { path: 'customer', chain: '["customer"]', type: 'object' },
    { path: 'customer.city', chain: '["customer"]["city"]', type: 'string' },
    { path: 'customer.address', chain: '["customer"]["address"]', type: 'object' },
    { path: 'customer.address.zip', chain: '["customer"]["address"]["zip"]', type: 'string' },
  ];
  const source = itemFieldCompletion(FIELDS);

  it('offers json at the envelope, not the payload fields', () => {
    // `items[0]` is the §17.1 item. The payload is one subscript in. Offering
    // `email` here is how an author writes a sibling of `json` that validate
    // then drops.
    const result = source(contextAt("total = items[0]['|"));
    expect(result?.options.map((option) => option.label)).toEqual(['json']);
  });

  it('offers the upstream step’s top-level fields under json', () => {
    const result = source(contextAt("total = items[0]['json']['|"));
    expect(result?.options.map((option) => option.label)).toEqual(['email', 'customer']);
    expect(result?.options[0]?.detail).toBe('string');
    // The half that matters before a run: `e.g.` is a value, and it comes from
    // a pin or a run when there is one.
    expect(result?.options[0]?.info).toBe('e.g. ada@example.com');
  });

  it('replaces the name alone, so closeBrackets’ quote survives', () => {
    // CodeMirror has already inserted `']` when the author typed the quote.
    // Applying `['email']` over the top of it leaves `['email']']`, which does
    // not parse — so `from` is just past the opening quote.
    const result = source(contextAt("items[0]['json']['ema|']"));
    expect(result?.from).toBe("items[0]['json']['".length);
    expect(result?.options[0]?.label).toBe('email');
    expect(result?.options[0]?.apply).toBeUndefined();
  });

  it('descends one level per subscript, not all of them at once', () => {
    // Inside `['` the text being replaced is a *single* subscript, so offering
    // `customer.city` there would apply a name that reads a field called
    // `customer.city` — which does not exist.
    const result = source(contextAt(`items[0]["json"]["customer"]["|`));
    expect(result?.options.map((option) => option.label)).toEqual(['city', 'address']);
    const deeper = source(contextAt(`items[0]["json"]["customer"]["address"]["|`));
    expect(deeper?.options.map((option) => option.label)).toEqual(['zip']);
  });

  it('completes in the loop body too, where correct code does its reading', () => {
    expect(
      source(contextAt("for item in items:\n    x = item['|"))?.options.map(
        (option) => option.label,
      ),
    ).toEqual(['json']);
    expect(
      source(contextAt("for item in items:\n    x = item['json']['|"))?.options.map(
        (option) => option.label,
      ),
    ).toEqual(['email', 'customer']);
  });

  it('takes either quote, because both languages take both', () => {
    expect(source(contextAt('items[0]["json"]["|'))?.options).toHaveLength(2);
    expect(source(contextAt("items[0]['json']['|"))?.options).toHaveLength(2);
  });

  it('says nothing where it has nothing to say', () => {
    // Not a subscript on a known binding; not a known binding; nothing known.
    expect(source(contextAt("x = other['|"))).toBeNull();
    expect(source(contextAt('items[0]|'))).toBeNull();
    expect(source(contextAt(`items[0]["nope"]["|`))).toBeNull();
    expect(source(contextAt(`items[0]["json"]["nope"]["|`))).toBeNull();
    expect(itemFieldCompletion([])(contextAt("items[0]['|"))).toBeNull();
    expect(itemFieldCompletion(undefined)(contextAt("items[0]['|"))).toBeNull();
  });

  it('leaves the @ popup alone, and is left alone by it', () => {
    // The two sources must never both open: `@` asks what can I read, this asks
    // what is in it, and by `items[0]['` the binding is already chosen.
    expect(codeCompletion({ itemFields: FIELDS })(contextAt("items[0]['|"))).toBeNull();
    expect(source(contextAt('total = @|'))).toBeNull();
  });
});
