import { describe, expect, it } from 'vitest';

import { inputAccessor, itemAccessor, itemLoopSnippet, subscriptPath } from '../steppanel/code-accessors';
import type { CatalogField, CatalogStep } from './catalog';
import { codeInsertStrategy, commitField, loopSnippet } from './insert-strategy';

function field(partial: Partial<CatalogField> & { path: string; label?: string }): CatalogField {
  return {
    id: partial.path,
    label: partial.label ?? partial.path,
    type: 'string',
    depth: 0,
    ...partial,
  };
}

const STEP: CatalogStep = {
  id: 'fetch_user',
  name: 'fetch_user',
  kindLabel: 'HTTP',
  manifest: { category: 'data', kind: 'action' },
  direct: true,
  live: true,
  fields: [],
};

// The same four awkward names B3 verified through `python3` and `node`: a
// space, a quote, a backslash and a leading digit — the shapes that break a
// hand-rolled `.field` accessor and are exactly why the bracket form exists.
const AWKWARD_PATHS = ['order id', 'say "hi"', 'back\\slash', '2fa', 'customer.city'];

describe('codeInsertStrategy — spelling parity (B3’s rule)', () => {
  const strategy = codeInsertStrategy();

  it('spells every field through itemAccessor, never a literal', () => {
    for (const path of AWKWARD_PATHS) {
      const chain = subscriptPath(path);
      const f = field({ path: chain });
      expect(strategy.spell(f, STEP)).toBe(itemAccessor(chain));
    }
  });

  it('carries the header microcopy the picker renders as its subtitle', () => {
    expect(strategy.verb).toMatch(/insert|drop|drag/i);
  });
});

describe('codeInsertStrategy.spellIndirect — D-CN1 option 2', () => {
  const strategy = codeInsertStrategy();

  it('spells the inserted text through inputAccessor, keyed by the field label', () => {
    const f = field({ path: '["email"]', label: 'email' });
    const result = strategy.spellIndirect!(f, STEP);
    expect(result?.text).toBe(inputAccessor('email'));
  });

  it('the side effect names an Input Data row carrying a $node() expression', () => {
    const f = field({ path: '["customer"]["email"]', label: 'customer.email' });
    const result = strategy.spellIndirect!(f, STEP);
    expect(result?.sideEffect).toEqual({
      kind: 'add-input-row',
      name: 'customer.email',
      expression: '{{ $node("fetch_user").json["customer"]["email"] }}',
    });
  });

  it('quotes an awkward step id or field the same way code-accessors would', () => {
    const f = field({ path: '["say \\"hi\\""]', label: 'say "hi"' });
    const step: CatalogStep = { ...STEP, id: 'weird "step"' };
    const result = strategy.spellIndirect!(f, step);
    // JSON.stringify — the same escaping code-accessors.ts uses for a name —
    // rather than hand-rolled quoting, so a quote in the step id or field
    // label cannot end the expression early.
    expect(result?.sideEffect.expression).toBe(
      '{{ $node("weird \\"step\\"").json["say \\"hi\\""] }}',
    );
  });
});

/** Phase 5's "done when": every insert path (tap, `⏎`, drop) has to produce
 *  the identical string from the strategy — `commitField` is the one branch
 *  `PickerBody.commit` and the drop handler both call through, so this is
 *  what actually guarantees that rather than three copies of the same `if`. */
describe('commitField', () => {
  const strategy = codeInsertStrategy();

  it('spells a direct field the same way strategy.spell does, with no side effect', () => {
    const f = field({ path: '["email"]', label: 'email' });
    expect(commitField(STEP, f, strategy)).toEqual({ text: strategy.spell(f, STEP) });
  });

  it('spells an indirect field the same way strategy.spellIndirect does, side effect included', () => {
    const indirect: CatalogStep = { ...STEP, id: 'earlier_step', direct: false };
    const f = field({ path: '["email"]', label: 'email' });
    const expected = strategy.spellIndirect!(f, indirect)!;
    expect(commitField(indirect, f, strategy)).toEqual({
      text: expected.text,
      sideEffect: expected.sideEffect,
    });
  });

  it('is null when the field is not reachable at all', () => {
    const indirect: CatalogStep = { ...STEP, id: 'earlier_step', direct: false };
    const f = field({ path: '["email"]', label: 'email' });
    const noIndirect = { ...strategy, spellIndirect: () => null };
    expect(commitField(indirect, f, noIndirect)).toBeNull();
  });
});

describe('loopSnippet', () => {
  it('is itemLoopSnippet, verbatim, for the step’s own language', () => {
    expect(loopSnippet('python').text).toBe(itemLoopSnippet('python'));
    expect(loopSnippet('javascript').text).toBe(itemLoopSnippet('javascript'));
  });

  it('carries the plain-verb label B3 argued for', () => {
    expect(loopSnippet('python').label).toBe(
      'Loop over every item instead of just the first',
    );
  });
});
