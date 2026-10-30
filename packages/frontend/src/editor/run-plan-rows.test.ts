import { describe, expect, it } from 'vitest';

import type { PlanSource, PlanStep } from '../lib/flows';
import {
  beforeSummary,
  compileRows,
  gateHint,
  gateMessage,
  outcomeSummary,
  planRows,
  planTotals,
  rowOutcome,
  runButtonLabel,
} from './run-plan-rows';

const step = (
  node_id: string,
  how: PlanStep['how'],
  available: PlanSource[],
  extra: Partial<PlanStep> = {},
): PlanStep => ({
  node_id,
  node_type: 't',
  name: node_id,
  how,
  from_run_id: how === 'recorded' ? 'run-e8f61d' : null,
  side_effecting: available.includes('send'),
  mode: null,
  options: (['reuse', 'case', 'run', 'send', 'preview', 'stop'] as PlanSource[]).map((source) => ({
    source,
    available: available.includes(source),
    reason: available.includes(source) ? null : 'no',
  })),
  ...extra,
});

/* StickStage, resumed from Render: Settings is reused, Voice has no saved
   output (the plan's gate blocks it, continue-gating D3), Upload was recorded
   but can't preview. */
const PLAN: PlanStep[] = [
  step('start', 'recorded', ['reuse', 'run'], { default: 'reuse', recorded_cost: { duration_ms: 1, tokens_in: 0, tokens_out: 0, cost_usd: 0 } }),
  step('settings', 'recorded', ['reuse', 'run'], { default: 'reuse' }),
  step('voice', 'run', ['send', 'preview'], { default: null }),
  step('render', 'run', ['run']),
  step('upload', 'recorded', ['reuse', 'send', 'stop'], { default: 'stop' }),
  step('elsewhere', 'skipped', []),
];
PLAN[3].default = 'run';

describe('run plan rows (resume-plan R7a)', () => {
  it('groups the rows around the start and fills in the defaults', () => {
    const rows = planRows(PLAN, 'render', {});
    expect(rows.map((row) => [row.step.node_id, row.group, row.choice])).toEqual([
      ['start', 'before', 'reuse'],
      ['settings', 'before', 'reuse'],
      ['voice', 'before', null],
      ['render', 'start', 'run'],
      ['upload', 'after', 'stop'],
    ]);
  });

  it('says what reuse saves', () => {
    expect(planTotals(planRows(PLAN, 'render', {})).savedMs).toBe(1);
  });

  it('compiles picks to rerun, live and stop_before, and is always a guarded run', () => {
    expect(compileRows(planRows(PLAN, 'render', {}))).toEqual({ rerun: [], stopBefore: ['upload'], live: [], dryRun: true });
    const rows = planRows(PLAN, 'render', { upload: 'send' });
    expect(compileRows(rows)).toEqual({ rerun: ['upload'], stopBefore: [], live: ['upload'], dryRun: true });
    expect(planTotals(rows).sends).toBe(1);
  });

  it('never takes a pick before the start, even with no default (D16, continue-gating D3)', () => {
    const rows = planRows(PLAN, 'render', { start: 'run', voice: 'send' });
    expect(rows[0]).toMatchObject({ group: 'before', choice: 'reuse', picked: false });
    expect(rows[2]).toMatchObject({ group: 'before', choice: null, picked: false });
    expect(compileRows(rows).live).toEqual([]);
  });

  it('drops a pick that is no longer possible back to the default', () => {
    const rows = planRows(PLAN, 'render', { upload: 'preview' });
    expect(rows[4]).toMatchObject({ choice: 'stop', picked: false });
  });

  it('labels the one run button with its start and its sends', () => {
    expect(runButtonLabel('run', undefined, 2)).toBe('Run draft · 2 send');
    expect(runButtonLabel('continue', 'Voice', 0)).toBe('Run from Voice');
    expect(runButtonLabel('resume', 'Render', 1)).toBe('Resume from Render · 1 send');
  });
});

describe('the gate and the folded start (continue-gating D7, D10)', () => {
  it('says why a start is blocked, naming the step and the data', () => {
    expect(gateMessage({ reason: 'no_saved_output', step: 'voice' }, 'Run #e8f61d')).toBe(
      'voice has no saved output in Run #e8f61d.',
    );
    expect(gateMessage({ reason: 'sent_nothing', step: 'has_email' }, 'Test case “Ada”')).toBe(
      'In test case “Ada”, has_email sent nothing to this step.',
    );
    expect(gateMessage({ reason: 'no_data', step: 'voice' }, 'No data')).toBe(
      'Pick a run or test case in Data from to continue from a step.',
    );
    expect(gateHint({ reason: 'no_saved_output', step: 'voice' })).toBe('needs voice');
    expect(gateHint({ reason: 'sent_nothing', step: 'has_email' })).toBe('has_email sent nothing');
  });

  it('sums the steps before the start by where each output comes from', () => {
    const before = planRows(PLAN, 'render', {}).filter((row) => row.group === 'before');
    expect(beforeSummary(before, 'run #e8f61d')).toBe('2 reused from run #e8f61d · 1 with no saved output');
    const cased = planRows(
      [step('start', 'run', ['run'], { default: 'run' }), step('settings', 'mocked', ['case'], { default: 'case' }), step('pin', 'pinned', ['reuse'], { default: 'reuse' }), step('render', 'run', ['run'])],
      'render',
      {},
    ).filter((row) => row.group === 'before');
    expect(beforeSummary(cased)).toBe('1 from the test case · 1 pinned · the trigger’s input');
  });
});

describe('rowOutcome / outcomeSummary (resume-plan R8)', () => {
  it('names what happened to each row in its own terms', () => {
    expect(rowOutcome('reuse', undefined, false)).toBe('reused');
    expect(rowOutcome('run', undefined, false)).toBe('pending');
    expect(rowOutcome('run', { status: 'running' }, false)).toBe('running');
    expect(rowOutcome('send', { status: 'succeeded' }, true)).toBe('sent');
    expect(rowOutcome('preview', { status: 'succeeded' }, true)).toBe('previewed');
    expect(rowOutcome('run', { status: 'succeeded' }, true)).toBe('ran');
    expect(rowOutcome('run', { status: 'failed' }, true)).toBe('failed');
    expect(rowOutcome('stop', undefined, false)).toBe('pending');
    expect(rowOutcome('stop', { status: 'skipped' }, true)).toBe('stopped');
    expect(rowOutcome('run', undefined, true)).toBe('not_reached');
  });

  it('sums the result line, leaving out what did not happen', () => {
    expect(outcomeSummary(['ran', 'ran', 'sent', 'reused', 'stopped', 'not_reached'])).toBe(
      '2 ran · 1 sent · 1 reused · stopped before 1',
    );
    expect(outcomeSummary([])).toBe('');
  });

  it('names the run the reused outputs came from (R10)', () => {
    expect(outcomeSummary(['reused', 'reused', 'sent'], 'run #e8f61d')).toBe('1 sent · 2 reused from run #e8f61d');
    expect(outcomeSummary(['ran'], 'run #e8f61d')).toBe('1 ran');
  });
});
