import { describe, expect, it } from 'vitest';

import type { PlanSource, PlanStep } from '../lib/flows';
import { compileRows, outcomeSummary, planRows, planTotals, rowOutcome, runButtonLabel } from './run-plan-rows';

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

/* StickStage, resumed from Render: Settings changed, Voice sends and needs a
   choice, Upload can't preview. */
const PLAN: PlanStep[] = [
  step('start', 'recorded', ['reuse', 'run'], { default: 'reuse', recorded_cost: { duration_ms: 1, tokens_in: 0, tokens_out: 0, cost_usd: 0 } }),
  step('settings', 'recorded', ['reuse', 'run'], { default: 'run' }),
  step('voice', 'recorded', ['reuse', 'send', 'preview'], {
    default: null,
    needs_choice: true,
    recorded_cost: { duration_ms: 74000, tokens_in: 0, tokens_out: 0, cost_usd: 0.02 },
  }),
  step('render', 'run', ['run']),
  step('upload', 'run', ['send', 'stop'], { default: 'stop' }),
  step('elsewhere', 'skipped', []),
];
PLAN[3].default = 'run';

describe('run plan rows (resume-plan R7a)', () => {
  it('groups the rows around the start and fills in the defaults', () => {
    const rows = planRows(PLAN, 'render', {});
    expect(rows.map((row) => [row.step.node_id, row.group, row.choice])).toEqual([
      ['start', 'before', 'reuse'],
      ['settings', 'before', 'run'],
      ['voice', 'before', null],
      ['render', 'start', 'run'],
      ['upload', 'after', 'stop'],
    ]);
  });

  it('waits for every choice before it runs (D1)', () => {
    expect(planTotals(planRows(PLAN, 'render', {})).toChoose).toBe(1);
    const totals = planTotals(planRows(PLAN, 'render', { voice: 'reuse' }));
    expect(totals.toChoose).toBe(0);
    expect(totals.savedMs).toBe(74001);
    expect(totals.savedUsd).toBeCloseTo(0.02);
  });

  it('compiles picks to rerun, live and stop_before, and is always a guarded run', () => {
    const rows = planRows(PLAN, 'render', { voice: 'send' });
    expect(compileRows(rows)).toEqual({
      rerun: ['settings', 'voice'],
      stopBefore: ['upload'],
      live: ['voice'],
      dryRun: true,
    });
    expect(planTotals(rows).sends).toBe(1);
  });

  it('keeps the default before the start, over a pick made when the step came later (D16)', () => {
    const rows = planRows(PLAN, 'render', { start: 'run', voice: 'reuse' });
    expect(rows[0]).toMatchObject({ group: 'before', choice: 'reuse', picked: false });
    // No default (nothing to fall back on): the pick still counts.
    expect(rows[2]).toMatchObject({ group: 'before', choice: 'reuse', picked: true });
  });

  it('drops a pick that is no longer possible back to the default', () => {
    const rows = planRows(PLAN, 'render', { settings: 'send' });
    expect(rows[1]).toMatchObject({ choice: 'run', picked: false });
  });

  it('labels the one run button with its start and its sends', () => {
    expect(runButtonLabel('run', undefined, 2)).toBe('Run draft · 2 send');
    expect(runButtonLabel('continue', 'Voice', 0)).toBe('Run from Voice');
    expect(runButtonLabel('resume', 'Render', 1)).toBe('Resume from Render · 1 send');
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
