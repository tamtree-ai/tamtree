import { describe, expect, it } from 'vitest';

import { newRunProgress, type RunProgress } from './run';
import { formatElapsed, runSummary } from './run-progress';
import type { NodeRunState } from './run';
import type { RunStatus } from './types';

const T0 = 1_700_000_000_000;

const node = (status: RunStatus): NodeRunState => ({
  status,
  outputRef: null,
  durationMs: null,
  stepStatus: null,
  error: null,
  startedAt: null,
});

function progress(
  nodes: Record<string, RunStatus>,
  overrides: Partial<RunProgress> = {},
): RunProgress {
  return {
    ...newRunProgress('run-1', 5, T0),
    nodes: Object.fromEntries(Object.entries(nodes).map(([id, s]) => [id, node(s)])),
    ...overrides,
  };
}

describe('formatElapsed', () => {
  it('always carries a unit', () => {
    expect(formatElapsed(0)).toBe('0s');
    // A sub-second run reading "0s" claims it took no time at all.
    expect(formatElapsed(400)).toBe('<1s');
    expect(formatElapsed(4_400)).toBe('4s');
    expect(formatElapsed(59_999)).toBe('59s');
    expect(formatElapsed(72_000)).toBe('1m 12s');
    expect(formatElapsed(7_500_000)).toBe('2h 5m');
  });

  it('never goes negative on a clock that jumped', () => {
    expect(formatElapsed(-5_000)).toBe('0s');
  });
});

describe('runSummary', () => {
  it('counts terminal steps, not started ones', () => {
    const summary = runSummary(
      progress({ a: 'succeeded', b: 'failed', c: 'running' }),
      5,
      T0,
      T0 + 12_000,
    );
    expect(summary.completed).toBe(2);
    expect(summary.total).toBe(5);
    expect(summary.fraction).toBeCloseTo(0.4);
  });

  it('states elapsed and steps, and never a percentage of time', () => {
    const summary = runSummary(progress({ a: 'succeeded' }), 5, T0, T0 + 12_000);
    expect(summary.label).toBe('12s · 1 of 5 steps');
    expect(summary.label).not.toMatch(/%/);
  });

  it('names a finished run in two layers — a short headline and the facts', () => {
    const done = progress(
      { a: 'succeeded', b: 'succeeded' },
      { status: 'succeeded', endedAt: T0 + 8_000 },
    );
    const summary = runSummary(done, 2, T0, T0 + 999_999);
    expect(summary.headline).toBe('Run succeeded');
    expect(summary.detail).toBe('8s · 2 of 2 steps');
    expect(summary.label).toBe('Ran in 8s · 2 of 2 steps');
  });

  it('keeps the failure reason off the headline', () => {
    const failed = progress(
      { a: 'succeeded', b: 'failed' },
      { status: 'failed', endedAt: T0 + 5_000 },
    );
    const summary = runSummary(failed, 5, T0);
    expect(summary.headline).toBe('Run failed');
    expect(summary.detail).toBe('5s · 2 of 5 steps');
    expect(summary.label).toBe('Run failed · 5s');
  });

  /* A finished run's elapsed time is a fixed number. Without `endedAt` the
     readout would keep climbing every time anything re-rendered it. */
  it('freezes elapsed at the moment the run ended', () => {
    const done = progress({ a: 'succeeded' }, { status: 'succeeded', endedAt: T0 + 3_000 });
    expect(runSummary(done, 1, T0, T0 + 60_000).elapsedMs).toBe(3_000);
    expect(runSummary(done, 1, T0, T0 + 600_000).elapsedMs).toBe(3_000);
  });

  it('stops and reports the failure', () => {
    const failed = progress(
      { a: 'succeeded', b: 'failed' },
      { status: 'failed', endedAt: T0 + 5_000 },
    );
    const summary = runSummary(failed, 5, T0);
    expect(summary.failed).toBe(true);
    expect(summary.label).toBe('Run failed · 5s');
    // The bar stops where the run stopped — it does not race to full.
    expect(summary.fraction).toBeCloseTo(0.4);
  });

  it('flags a failure the run status has not caught up with yet', () => {
    // `step_complete` with a failure arrives before `run_failed`.
    expect(runSummary(progress({ a: 'failed' }), 5, T0).failed).toBe(true);
  });

  /* A loop's inner steps can report more ids than the flow has nodes; the bar
     must not overshoot, and the count must not read "7 of 5". */
  it('clamps a run that reports more steps than the flow has', () => {
    const summary = runSummary(
      progress({ a: 'succeeded', b: 'succeeded', c: 'succeeded' }),
      2,
      T0,
      T0 + 1_000,
    );
    expect(summary.fraction).toBe(1);
    expect(summary.label).toBe('1s · 2 of 2 steps');
  });

  it('degrades sanely when the step total is unknown', () => {
    const summary = runSummary(progress({ a: 'succeeded' }), 0, T0, T0 + 1_000);
    expect(summary.fraction).toBe(0);
    expect(summary.label).toBe('1s · 1 steps');
  });

  it('is at zero before anything has reported', () => {
    const summary = runSummary(progress({}), 5, T0, T0);
    expect(summary).toMatchObject({ completed: 0, fraction: 0, failed: false, elapsed: '0s' });
  });
});

/* W2: the header chip appends spend once the run has actually stopped — a
   mid-run number would imply a precision the event stream doesn't guarantee
   (cost arrives via `usage`, not per-step). */
describe('runSummary — cost (W2)', () => {
  it('never appends cost while the run is still in flight', () => {
    const running = progress(
      { a: 'succeeded' },
      { usage: { tokensIn: 10, tokensOut: 5, costUsd: 0.012 } },
    );
    expect(runSummary(running, 5, T0, T0 + 12_000).label).toBe('12s · 1 of 5 steps');
  });

  it('appends cost on a succeeded run that spent something', () => {
    const done = progress(
      { a: 'succeeded', b: 'succeeded' },
      { status: 'succeeded', endedAt: T0 + 12_000, usage: { tokensIn: 10, tokensOut: 5, costUsd: 0.012 } },
    );
    expect(runSummary(done, 2, T0, T0 + 999_999).label).toBe('Ran in 12s · 2 of 2 steps · $0.012');
  });

  it('omits the cost segment when the run spent nothing', () => {
    const done = progress(
      { a: 'succeeded' },
      { status: 'succeeded', endedAt: T0 + 8_000, usage: { tokensIn: 0, tokensOut: 0, costUsd: 0 } },
    );
    expect(runSummary(done, 1, T0, T0 + 999_999).label).toBe('Ran in 8s · 1 of 1 steps');
  });

  it('omits the cost segment when no usage event ever arrived', () => {
    const done = progress({ a: 'succeeded' }, { status: 'succeeded', endedAt: T0 + 8_000 });
    expect(runSummary(done, 1, T0, T0 + 999_999).label).toBe('Ran in 8s · 1 of 1 steps');
  });

  it('appends cost on a failed run too', () => {
    const failed = progress(
      { a: 'failed' },
      { status: 'failed', endedAt: T0 + 5_000, usage: { tokensIn: 3, tokensOut: 2, costUsd: 0.0002 } },
    );
    expect(runSummary(failed, 1, T0).label).toBe('Run failed · 5s · <$0.001');
  });
});
