import { describe, expect, it } from 'vitest';

import type { ParamField } from '../types';
import { CARD_INVENTORY, claimCardFields, planCards, summarizeCard } from './card-inventory';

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

describe('claimCardFields — a gated field a card names is the card\'s', () => {
  const gated = (name: string, on: Record<string, unknown[]>) =>
    field(name, { display_options: { show: on } });

  it('puts a Cloud Function step\'s gated fields on its cards, not under Advanced', () => {
    /* The bug: Inputs, Region, Body, Timeout and Calls at once each show only
       under a condition, so `paramGroup` sent them to Advanced and the step's
       own cards never saw them — Inputs was under Error handling & retries. */
    const grouped = claimCardFields('tamtree.cloud_function', {
      setup: [field('provider'), field('function'), field('mode'), field('wait_for')],
      advanced: [
        gated('region', { provider: ['aws_lambda'] }),
        gated('input_data', { mode: ['envelope'] }),
        gated('timeout_s', { wait_for: ['result'] }),
        gated('unlisted', { mode: ['envelope'] }),
      ],
    });
    expect(grouped.advanced.map((f) => f.name)).toEqual(['unlisted']);

    const plan = planCards('tamtree.cloud_function', grouped.setup);
    const card = (title: string) =>
      plan.cards.find((c) => c.spec.title === title)?.fields.map((f) => f.name);
    expect(card('Function')).toEqual(['provider', 'region', 'function']);
    expect(card('What it sends')).toEqual(['mode', 'input_data']);
    expect(card('Waiting & limits')).toEqual(['wait_for', 'timeout_s']);
  });

  it("says on the collapsed What it sends card when the step checks first", () => {
    const sends = CARD_INVENTORY['tamtree.cloud_function'].find((c) => c.title === 'What it sends');
    expect(sends?.summary?.({ mode: 'envelope', check_first: 'before' })).toBe(
      'Items, inputs and variables · checked first',
    );
    expect(sends?.summary?.({ mode: 'envelope', check_first: 'only' })).toBe(
      'Items, inputs and variables · check only',
    );
    expect(sends?.summary?.({ mode: 'raw', check_first: 'only' })).toBe('A body you build');
  });

  it('counts what the function takes and returns on the collapsed Shapes card', () => {
    const shapes = CARD_INVENTORY['tamtree.cloud_function'].find((c) => c.title === 'Shapes');
    expect(shapes?.summary?.({})).toBe('Not described yet');
    const object = (...names: string[]) => ({
      type: 'object',
      properties: Object.fromEntries(names.map((name) => [name, { type: 'string' }])),
    });
    expect(
      shapes?.summary?.({ input_schema: object('topic'), output_schema: object('video', 'title') }),
    ).toBe('takes 1 · returns 2 fields');
  });

  it('leaves Advanced alone for a step with no entry, and honours an explicit group', () => {
    const plugin = { setup: [field('a')], advanced: [gated('b', { a: ['x'] })] };
    expect(claimCardFields('acme.whatever', plugin)).toEqual(plugin);

    const pinned = gated('region', { provider: ['aws_lambda'] });
    pinned.group = 'advanced';
    const grouped = claimCardFields('tamtree.cloud_function', { setup: [], advanced: [pinned] });
    expect(grouped.advanced).toEqual([pinned]);
  });
});

describe('summarizeCard — what a collapsed card says about itself (B4)', () => {
  it('counts the entries behind the twisty', () => {
    const fields = [field('input_data', { type: 'collection' })];
    expect(summarizeCard(fields, { input_data: [{ key: 'a' }, { key: 'b' }] })).toEqual({
      count: 2,
      needsAttention: false,
    });
  });

  it('says zero rather than nothing for a list-shaped card that is empty', () => {
    // "0 inputs" is the fact that lets you skip the card without opening it.
    expect(summarizeCard([field('input_data', { type: 'collection' })], {})).toEqual({
      count: 0,
      needsAttention: false,
    });
  });

  it('counts nothing for a card that holds no list', () => {
    // `null`, not `0`: "0 of nothing" is a number that means nothing, and a
    // Limits card reading `0` beside its heading would be actively misleading.
    expect(summarizeCard([field('timeout_s', { type: 'number' })], { timeout_s: 30 }).count).toBe(
      null,
    );
  });

  it('raises the dot for a required field left empty', () => {
    // The half a count cannot carry: an unfilled requirement reads as `0`
    // exactly like a card you have simply not needed yet.
    expect(summarizeCard([field('code', { required: true })], {}).needsAttention).toBe(true);
    expect(
      summarizeCard([field('code', { required: true })], { code: 'x = 1' }).needsAttention,
    ).toBe(false);
  });

  it('treats 0 and false as answers, not as gaps', () => {
    // A timeout of 0 and a switch turned off are decisions. Marking them would
    // put an attention dot on a step nobody has to touch.
    expect(
      summarizeCard([field('timeout_s', { type: 'number', required: true })], { timeout_s: 0 })
        .needsAttention,
    ).toBe(false);
    expect(
      summarizeCard([field('network', { type: 'boolean', required: true })], { network: false })
        .needsAttention,
    ).toBe(false);
  });

  it('falls back to the field default before calling it empty', () => {
    expect(
      summarizeCard([field('packages', { type: 'collection', required: true, default: ['x'] })], {})
        .needsAttention,
    ).toBe(false);
  });
});

describe('the Code step opens on what you are writing (B4)', () => {
  it('does not give named values a sibling Inputs card', () => {
    expect(CARD_INVENTORY['tamtree.code']!.some((spec) => spec.title === 'Inputs')).toBe(false);
    expect(CARD_INVENTORY['tamtree.code']![0]!.fields).toEqual(['language', 'code', 'input_data']);
  });

  it('leaves Packages shut whether or not it has entries', () => {
    // Reference material you set once, not something you read while writing the
    // code beside it — the distinction `openWhenFilled` exists to draw.
    const packages = CARD_INVENTORY['tamtree.code']!.find((spec) => spec.title === 'Packages')!;
    expect(packages.collapsible).toBe(true);
    expect(packages.openWhenFilled).toBeUndefined();
  });

  it('leaves the Code card itself always open', () => {
    const code = CARD_INVENTORY['tamtree.code']!.find((spec) => spec.title === 'Code')!;
    expect(code.collapsible).toBeUndefined();
  });

  it('orders the four settings cards Code, Output shape, Packages, Limits & access (§B5)', () => {
    expect(CARD_INVENTORY['tamtree.code']!.map((spec) => spec.title)).toEqual([
      'Code',
      'Output shape',
      'Packages',
      'Limits & access',
    ]);
  });
});

/** Design spec §B5: a per-card value summary — "math (stdlib)", "10s · no
 *  network" — in place of the static description/count. Only `tamtree.code`
 *  entries carry one this phase; every other inventory entry's `summary` is
 *  `undefined`, which `summarizeCard`'s caller (`ParamPanel.tsx`) already
 *  treats as "keep today's behaviour". */
describe('CARD_INVENTORY[tamtree.code] — value summaries (§B5 Phase 6)', () => {
  const cardSummary = (title: string) =>
    CARD_INVENTORY['tamtree.code']!.find((spec) => spec.title === title)!.summary!;

  describe('Output shape', () => {
    const summary = cardSummary('Output shape');

    it('says "Not defined yet" with no schema', () => {
      expect(summary({})).toBe('Not defined yet');
      expect(summary({ output_schema: null })).toBe('Not defined yet');
    });

    it('counts the declared top-level fields', () => {
      expect(
        summary({
          output_schema: { type: 'object', properties: { email: { type: 'string' } } },
        }),
      ).toBe('1 field');
      expect(
        summary({
          output_schema: {
            type: 'object',
            properties: { email: { type: 'string' }, id: { type: 'integer' } },
          },
        }),
      ).toBe('2 fields');
    });
  });

  describe('Packages', () => {
    const summary = cardSummary('Packages');

    it('says "Standard library only" when nothing is declared', () => {
      expect(summary({})).toBe('Standard library only');
      expect(summary({ packages: [] })).toBe('Standard library only');
    });

    it('names the declared packages', () => {
      expect(summary({ packages: ['requests'] })).toBe('requests');
      expect(summary({ packages: [{ name: 'requests', version: '2.31' }, 'ujson'] })).toBe(
        'requests, ujson',
      );
    });
  });

  describe('Limits & access', () => {
    const summary = cardSummary('Limits & access');

    it('matches the mock’s own example: a timeout and no network', () => {
      expect(summary({ timeout_s: 10, network: 'off' })).toBe('10s · no network');
    });

    it('says "no limit" for an unset timeout', () => {
      expect(summary({ network: 'off' })).toBe('no limit · no network');
      expect(summary({ timeout_s: null, network: 'off' })).toBe('no limit · no network');
    });

    it('names full network access and an allowlist distinctly', () => {
      expect(summary({ timeout_s: 5, network: 'full' })).toBe('5s · full network');
      expect(summary({ timeout_s: 5, network: 'allowlist' })).toBe('5s · allowlist');
    });
  });
});
