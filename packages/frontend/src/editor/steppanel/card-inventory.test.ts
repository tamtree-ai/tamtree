import { describe, expect, it } from 'vitest';

import type { ParamField } from '../types';
import { CARD_INVENTORY, planCards } from './card-inventory';

const field = (name: string, extra: Partial<ParamField> = {}): ParamField =>
  ({ name, label: name, type: 'string', ...extra }) as ParamField;

describe('planCards', () => {
  it('leaves a step with no entry exactly as it was', () => {
    // The property that makes an opt-in inventory safe: a plugin node, or one
    // nobody thought about, renders today's layout unchanged.
    const fields = [field('a'), field('b')];
    expect(planCards('acme.whatever', fields)).toEqual({ cards: [], rest: fields });
  });

  it('groups a Code step into its cards, in the inventory order', () => {
    const fields = [
      field('code', { type: 'code' }),
      field('language', { type: 'options' }),
      field('packages', { type: 'json' }),
      field('timeout_s', { type: 'number' }),
    ];
    const plan = planCards('tamtree.code', fields);
    expect(plan.cards.map((card) => card.spec.title)).toEqual([
      'Code',
      'Packages',
      'Limits & access',
    ]);
    // Within a card, the inventory's order — not the manifest's. `language`
    // before `code` is the point: you pick the language, then write in it.
    expect(plan.cards[0].fields.map((f) => f.name)).toEqual(['language', 'code']);
  });

  it('never drops a field no card claimed', () => {
    /* The rule that answers `param-groups.ts`'s objection: a param added to a
       node tomorrow shows up tomorrow, without anyone editing the inventory. */
    const plan = planCards('tamtree.code', [field('code', { type: 'code' }), field('brand_new')]);
    expect(plan.rest.map((f) => f.name)).toEqual(['brand_new']);
  });

  it('does not render a card whose fields are all hidden', () => {
    // `network_hosts` only appears once `network` is `allowlist`, so a Code
    // step at rest has no Limits card content beyond the timeout — and a card
    // with nothing in it is a heading over a gap.
    const plan = planCards('tamtree.code', [field('code', { type: 'code' })]);
    expect(plan.cards.map((card) => card.spec.title)).toEqual(['Code']);
  });

  it('keeps a data card even when the step has no fields for it', () => {
    /* The If step's whole panel: one condition, and the branches card that has
       no fields at all. An `extra` is content the panel supplies. */
    const plan = planCards('tamtree.if', [field('condition', { required: true })]);
    expect(plan.cards.map((card) => card.spec.title)).toEqual(['Condition', 'Branches']);
    expect(plan.cards[1].spec.extra).toBe('branches');
    expect(plan.rest).toEqual([]);
  });

  it('claims each field once', () => {
    for (const [name, specs] of Object.entries(CARD_INVENTORY)) {
      const claimed = specs.flatMap((spec) => spec.fields ?? []);
      expect(new Set(claimed).size, `${name} names a field twice`).toBe(claimed.length);
    }
  });
});
