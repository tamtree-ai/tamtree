import { describe, expect, it } from 'vitest';

import {
  addContext,
  removeContext,
  resolveContextIds,
  resolveContextSteps,
  WHOLE_FLOW,
  type ContextStep,
} from './context';

const STEPS: ContextStep[] = [
  { id: 'trigger_1', label: 'When called', typeLabel: 'Manual Trigger' },
  { id: 'http_1', label: 'Fetch feed', typeLabel: 'HTTP Request' },
  { id: 'code_1', label: 'Parity', typeLabel: 'Code' },
];

describe('resolveContextIds', () => {
  it('is the whole flow when nothing is selected', () => {
    expect(resolveContextIds(WHOLE_FLOW, null, STEPS)).toEqual([]);
  });

  it('mirrors the canvas selection until the context is touched', () => {
    expect(resolveContextIds(WHOLE_FLOW, 'http_1', STEPS)).toEqual(['http_1']);
  });

  it('drops a chip whose step has been deleted', () => {
    // A chip outlives the step it names by one render; a turn must never be
    // aimed at something the definition it travels with does not contain.
    const context = addContext(WHOLE_FLOW, null, STEPS, 'code_1');

    expect(resolveContextIds(context, null, STEPS.slice(0, 2))).toEqual([]);
  });
});

describe('editing the context', () => {
  it('stops mirroring the selection once a step is added', () => {
    const context = addContext(WHOLE_FLOW, 'http_1', STEPS, 'code_1');

    expect(resolveContextIds(context, 'http_1', STEPS)).toEqual(['http_1', 'code_1']);
    // The point of B3: browsing the canvas no longer re-aims a curated turn.
    expect(resolveContextIds(context, 'trigger_1', STEPS)).toEqual(['http_1', 'code_1']);
  });

  it('does not add the same step twice', () => {
    const once = addContext(WHOLE_FLOW, null, STEPS, 'code_1');

    expect(resolveContextIds(addContext(once, null, STEPS, 'code_1'), null, STEPS)).toEqual([
      'code_1',
    ]);
  });

  it('keeps the mirrored chip off when it is removed while still selected', () => {
    // Falling back to mirroring here would put the chip straight back — the
    // remove button would do nothing at all.
    const context = removeContext(WHOLE_FLOW, 'http_1', STEPS, 'http_1');

    expect(resolveContextIds(context, 'http_1', STEPS)).toEqual([]);
  });

  it('mirrors again once the selection moves to a different step', () => {
    // "Not this step" is a statement about a step. Selecting another one is a
    // new statement, and an empty pin that outlived it would be an invisible
    // mode — `Whole flow` behaving two different ways.
    const context = removeContext(WHOLE_FLOW, 'http_1', STEPS, 'http_1');

    expect(resolveContextIds(context, 'code_1', STEPS)).toEqual(['code_1']);
  });

  it('mirrors again after a row cleared with nothing selected', () => {
    // The other way to reach an empty pin: pick two steps from the picker with
    // no selection, then remove both. `null` is a selection like any other, or
    // this one path leaves a `Whole flow` that never mirrors again.
    const context = removeContext(
      addContext(WHOLE_FLOW, null, STEPS, 'code_1'),
      null,
      STEPS,
      'code_1',
    );

    expect(resolveContextIds(context, null, STEPS)).toEqual([]);
    expect(resolveContextIds(context, 'trigger_1', STEPS)).toEqual(['trigger_1']);
  });

  it('does not expire a curated set when the selection moves', () => {
    // A set with a chip in it is a decision; only the *empty* pin expires.
    const curated = addContext(WHOLE_FLOW, 'trigger_1', STEPS, 'http_1');

    expect(resolveContextIds(curated, 'code_1', STEPS)).toEqual(['trigger_1', 'http_1']);
  });
});

describe('resolveContextSteps', () => {
  it('returns chips in execution order, not the order they were added', () => {
    const context = addContext(addContext(WHOLE_FLOW, null, STEPS, 'code_1'), null, STEPS, 'http_1');

    expect(resolveContextSteps(context, null, STEPS).map((step) => step.id)).toEqual([
      'http_1',
      'code_1',
    ]);
    // The wire inherits that order. The two disagreeing makes the chips a
    // description of something other than what was sent.
    expect(resolveContextIds(context, null, STEPS)).toEqual(['http_1', 'code_1']);
  });
});
