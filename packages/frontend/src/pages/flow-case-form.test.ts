import { describe, expect, it } from 'vitest';

import type { FlowCase } from '../lib/evals';
import { caseFromForm, emptyForm, formFromCase, parseValue } from './flow-case-form';

const CASE: FlowCase = {
  id: 'c1',
  suite_id: 's1',
  name: 'Big invoice',
  input: {},
  weight: 1,
  source: 'manual',
  source_run_id: null,
  last: null,
  assertions: [
    { type: 'equals', path: 'subject', value: 'Final notice' },
    { type: 'contains', step: 'draft', value: 'overdue' },
    { type: 'judge', rubric: 'polite', threshold: 3 },
  ],
  fixture: {
    v: 1,
    scope: { kind: 'flow' },
    trigger: { node: 'start', items: [{ json: { amount: 5000 } }] },
    mocks: { draft: { port: 'main', items: [{ json: { text: 'Hi' } }] } },
    variables: { tier: 'gold' },
    overrides: { draft: { model: 'anthropic/claude-haiku', temperature: 0 } },
    live: ['send'],
  },
};

describe('flow case form', () => {
  it('reads values as JSON when they parse, else as text', () => {
    expect(parseValue('42')).toBe(42);
    expect(parseValue('true')).toBe(true);
    expect(parseValue('{"a": 1}')).toEqual({ a: 1 });
    expect(parseValue('Final notice')).toBe('Final notice');
  });

  it('round-trips a case through the form unchanged', () => {
    const result = caseFromForm(formFromCase(CASE), CASE.fixture);
    expect(result).toEqual({
      ok: true,
      name: 'Big invoice',
      fixture: { ...CASE.fixture, trigger: { node: 'start', items: [{ json: { amount: 5000 } }] } },
      assertions: CASE.assertions,
    });
  });

  it('shows the editable checks as rows and keeps the others', () => {
    const form = formFromCase(CASE);
    expect(form.checks).toEqual([
      { target: '', type: 'equals', path: 'subject', value: 'Final notice' },
      { target: 'draft', type: 'contains', path: '', value: 'overdue' },
    ]);
    expect(form.otherChecks).toEqual([{ type: 'judge', rubric: 'polite', threshold: 3 }]);
    expect(form.overrides).toContainEqual({ step: 'draft', param: 'temperature', value: '0' });
  });

  it('builds a whole-flow case from a new form and drops empty rows', () => {
    const form = {
      ...emptyForm(),
      name: '  Small invoice ',
      payload: '[{"amount": 5}, {"amount": 6}]',
      overrides: [{ step: 'draft', param: 'model', value: 'x' }, { step: '', param: '', value: '' }],
      checks: [
        { target: '', type: 'equals' as const, path: 'total', value: '11' },
        { target: '', type: 'equals' as const, path: '', value: '' },
      ],
    };
    const result = caseFromForm(form);
    expect(result).toEqual({
      ok: true,
      name: 'Small invoice',
      fixture: {
        v: 1,
        scope: { kind: 'flow' },
        trigger: { items: [{ json: { amount: 5 } }, { json: { amount: 6 } }] },
        mocks: {},
        variables: {},
        overrides: { draft: { model: 'x' } },
        live: [],
      },
      assertions: [{ type: 'equals', path: 'total', value: 11 }],
    });
  });

  it('says what is wrong instead of saving', () => {
    expect(caseFromForm({ ...emptyForm(), payload: '{oops' })).toEqual({
      ok: false,
      error: 'The input is not valid JSON.',
    });
    expect(
      caseFromForm({ ...emptyForm(), overrides: [{ step: 'draft', param: '', value: '1' }] }),
    ).toEqual({ ok: false, error: 'Each setting override needs a step and a setting.' });
    expect(
      caseFromForm({ ...emptyForm(), stubs: [{ step: 'draft', port: 'main', items: 'nope' }] }),
    ).toEqual({ ok: false, error: 'The stub for draft is not valid JSON.' });
  });

  it('keeps a stubbed step out of the live list', () => {
    const form = { ...formFromCase(CASE), stubs: [{ step: 'send', port: 'main', items: '{}' }] };
    const result = caseFromForm(form, CASE.fixture);
    expect(result.ok && result.fixture.live).toEqual([]);
  });
});
