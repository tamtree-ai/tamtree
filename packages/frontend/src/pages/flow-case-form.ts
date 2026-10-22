/**
 * flow-test-management R6: a whole-flow test case as the case editor edits it.
 *
 * A case is an **input** (the trigger payload), a **configuration** (flow
 * variables and step setting overrides), the **expected** output (checks on
 * the final output, or on one step), and optional **stubs** (steps that don't
 * run and return a fixed output). Values are typed as text and read as JSON
 * when they parse, so `42`, `true` and `{"a": 1}` keep their types and
 * anything else is a string.
 */

import type { EvalAssertion, FlowCase, FlowFixture } from '../lib/evals';

/** The check types the editor writes; any other type is kept as it is. */
export const EDITABLE_CHECKS = ['equals', 'contains', 'not_contains', 'regex'] as const;
export type EditableCheck = (typeof EDITABLE_CHECKS)[number];

export const CHECK_LABEL: Record<EditableCheck, string> = {
  equals: 'equals',
  contains: 'contains',
  not_contains: 'does not contain',
  regex: 'matches pattern',
};

export interface CheckRow {
  /** '' = the flow's final output; otherwise a step id. */
  target: string;
  type: EditableCheck;
  /** A dot-path into the output item's json; '' = the whole output. */
  path: string;
  value: string;
}

export interface CaseForm {
  name: string;
  payload: string;
  variables: Array<{ name: string; value: string }>;
  overrides: Array<{ step: string; param: string; value: string }>;
  checks: CheckRow[];
  /** Checks of a type this editor doesn't write (judge, item_count…): kept. */
  otherChecks: EvalAssertion[];
  stubs: Array<{ step: string; port: string; items: string }>;
}

/** Text for a value: strings as they are, everything else as JSON. */
export function valueText(value: unknown): string {
  return typeof value === 'string' ? value : JSON.stringify(value);
}

/** A typed value: JSON when it parses, else the text itself. */
export function parseValue(text: string): unknown {
  const trimmed = text.trim();
  if (trimmed === '') return '';
  try {
    return JSON.parse(trimmed) as unknown;
  } catch {
    return text;
  }
}

function pretty(value: unknown): string {
  return JSON.stringify(value, null, 2);
}

function isEditable(assertion: EvalAssertion): boolean {
  return (
    (EDITABLE_CHECKS as readonly string[]).includes(assertion.type) &&
    (assertion.source ?? 'output') === 'output' &&
    (assertion.port ?? 'main') === 'main' &&
    (assertion.items ?? 'first') === 'first'
  );
}

export function emptyForm(): CaseForm {
  return {
    name: '',
    payload: '{}',
    variables: [],
    overrides: [],
    checks: [{ target: '', type: 'equals', path: '', value: '' }],
    otherChecks: [],
    stubs: [],
  };
}

export function formFromCase(testCase: FlowCase): CaseForm {
  const fixture = testCase.fixture;
  const items = (fixture?.trigger?.items ?? []).map(
    (item) => (item as { json?: unknown }).json ?? item,
  );
  return {
    name: testCase.name,
    payload: pretty(items.length === 1 ? items[0] : items),
    variables: Object.entries(fixture?.variables ?? {}).map(([name, value]) => ({
      name,
      value: valueText(value),
    })),
    overrides: Object.entries(fixture?.overrides ?? {}).flatMap(([step, params]) =>
      Object.entries(params).map(([param, value]) => ({ step, param, value: valueText(value) })),
    ),
    checks: testCase.assertions.filter(isEditable).map((assertion) => ({
      target: typeof assertion.step === 'string' ? assertion.step : '',
      type: assertion.type as EditableCheck,
      path: typeof assertion.path === 'string' ? assertion.path : '',
      value: valueText(assertion.value),
    })),
    otherChecks: testCase.assertions.filter((assertion) => !isEditable(assertion)),
    stubs: Object.entries(fixture?.mocks ?? {}).map(([step, mock]) => ({
      step,
      port: mock.port,
      items: pretty(mock.items.map((item) => (item as { json?: unknown }).json ?? item)),
    })),
  };
}

export type FormResult =
  | { ok: true; name: string; fixture: FlowFixture; assertions: EvalAssertion[] }
  | { ok: false; error: string };

function parseJson(text: string, what: string): { ok: true; value: unknown } | { ok: false; error: string } {
  try {
    return { ok: true, value: JSON.parse(text) as unknown };
  } catch {
    return { ok: false, error: `${what} is not valid JSON.` };
  }
}

const asItems = (value: unknown) =>
  (Array.isArray(value) ? value : [value]).map((json) => ({ json }) as Record<string, unknown>);

/** The case to save, or the first thing wrong with the form. `base` keeps
 *  what the editor doesn't show (the trigger's node, the live list). */
export function caseFromForm(form: CaseForm, base?: FlowFixture | null): FormResult {
  const payload = parseJson(form.payload, 'The input');
  if (!payload.ok) return payload;

  const variables: Record<string, unknown> = {};
  for (const row of form.variables) {
    if (row.name.trim()) variables[row.name.trim()] = parseValue(row.value);
  }

  const overrides: Record<string, Record<string, unknown>> = {};
  for (const row of form.overrides) {
    if (!row.step && !row.param.trim()) continue;
    if (!row.step || !row.param.trim()) {
      return { ok: false, error: 'Each setting override needs a step and a setting.' };
    }
    overrides[row.step] = { ...(overrides[row.step] ?? {}), [row.param.trim()]: parseValue(row.value) };
  }

  const mocks: FlowFixture['mocks'] = {};
  for (const stub of form.stubs) {
    if (!stub.step) continue;
    const items = parseJson(stub.items, `The stub for ${stub.step}`);
    if (!items.ok) return items;
    mocks[stub.step] = { port: stub.port || 'main', items: asItems(items.value) };
  }

  const checks: EvalAssertion[] = [];
  for (const row of form.checks) {
    if (row.value.trim() === '' && row.path.trim() === '') continue;
    const value = row.type === 'equals' ? parseValue(row.value) : row.value;
    checks.push({
      type: row.type,
      value: value as string,
      ...(row.path.trim() ? { path: row.path.trim() } : {}),
      ...(row.target ? { step: row.target } : {}),
    });
  }

  return {
    ok: true,
    name: form.name.trim() || 'New test case',
    fixture: {
      v: 1,
      scope: { kind: 'flow' },
      trigger: { ...(base?.trigger?.node ? { node: base.trigger.node } : {}), items: asItems(payload.value) },
      mocks,
      variables,
      overrides,
      live: (base?.live ?? []).filter((step) => !(step in mocks)),
    },
    assertions: [...checks, ...form.otherChecks],
  };
}
