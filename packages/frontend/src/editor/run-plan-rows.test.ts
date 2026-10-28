import { describe, expect, it } from 'vitest';

import type { PlanSource, PlanStep } from '../lib/flows';
import { compileRows, planRows, planTotals, runButtonLabel } from './run-plan-rows';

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
