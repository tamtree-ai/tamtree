import { describe, expect, it } from 'vitest';

import { groupParams, paramGroup } from './param-groups';
import type { ParamField } from './types';

const field = (overrides: Partial<ParamField> = {}): ParamField => ({
  name: 'thing',
  label: 'Thing',
  type: 'string',
  ...overrides,
});

describe('paramGroup', () => {
  it('lets an explicit group win over everything', () => {
    // A node author who knows better says so in the manifest, next to the
    // field — including against what the fallback would have concluded.
    expect(paramGroup(field({ required: true, group: 'advanced' }))).toBe('advanced');
    expect(
      paramGroup(field({ display_options: { show: { mode: ['batch'] } }, group: 'setup' })),
    ).toBe('setup');
  });

  it('puts required fields in Setup', () => {
    expect(paramGroup(field({ required: true }))).toBe('setup');
  });

  /* A gated field exists to refine a choice already made, so by construction
     it is never the choice itself. */
  it('puts a conditionally-shown field in Advanced', () => {
    expect(paramGroup(field({ display_options: { show: { mode: ['batch'] } } }))).toBe('advanced');
  });

  it('treats an empty gate as no gate', () => {
    expect(paramGroup(field({ display_options: { show: {} } }))).toBe('setup');
    expect(paramGroup(field({ display_options: null }))).toBe('setup');
  });

  /* A notice explains its neighbour, so it belongs beside it. Burying one in
     Advanced separates the warning from the thing it warns about. */
  it('keeps notices with what they explain', () => {
    expect(paramGroup(field({ type: 'notice' }))).toBe('setup');
  });

  it('defaults an ordinary optional field to Setup', () => {
    expect(paramGroup(field())).toBe('setup');
  });
});

describe('groupParams', () => {
  it('preserves manifest order within each section', () => {
    const fields = [
      field({ name: 'a', required: true }),
      field({ name: 'b', display_options: { show: { a: ['x'] } } }),
      field({ name: 'c' }),
      field({ name: 'd', display_options: { show: { a: ['y'] } } }),
    ];
    const { setup, advanced } = groupParams(fields);
    expect(setup.map((f) => f.name)).toEqual(['a', 'c']);
    expect(advanced.map((f) => f.name)).toEqual(['b', 'd']);
  });

  it('handles an all-setup and an all-advanced node', () => {
    expect(groupParams([field({ required: true })]).advanced).toEqual([]);
    expect(groupParams([field({ group: 'advanced' })]).setup).toEqual([]);
    expect(groupParams([])).toEqual({ setup: [], advanced: [] });
  });

  /* The acceptance case from the plan: a real node nobody annotated must still
     bucket sanely on the fallback alone. `tamtree.loop`'s manifest shape —
     `flow_id` and `mode` ungated, the rest gated on `mode` — is what this is. */
  it('buckets an unannotated node sensibly', () => {
    const loop = [
      field({ name: 'flow_id', required: true }),
      field({ name: 'mode', required: true }),
      field({ name: 'batch_size', display_options: { show: { mode: ['batch'] } } }),
      field({ name: 'condition', display_options: { show: { mode: ['while'] } } }),
      field({ name: 'max_iterations' }),
    ];
    const { setup, advanced } = groupParams(loop);
    expect(setup.map((f) => f.name)).toEqual(['flow_id', 'mode', 'max_iterations']);
    expect(advanced.map((f) => f.name)).toEqual(['batch_size', 'condition']);
    // Neither section is empty, which is the thing that makes the split worth
    // having at all.
    expect(setup.length).toBeGreaterThan(0);
    expect(advanced.length).toBeGreaterThan(0);
  });
});
