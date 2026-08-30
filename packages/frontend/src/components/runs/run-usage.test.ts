import { describe, expect, it } from 'vitest';

import type { StepOut } from '../../lib/flows';
import { runUsage } from './run-usage';

/* Moved here with the function itself (Bucket 2, B3). It used to live in
   `RunDetailPage.test.tsx`, which is where it was written and where it would
   have stayed pinning the arithmetic to one of the two surfaces that now share
   it. */

const step = (overrides: Partial<StepOut>): StepOut => ({
  step_index: 0,
  node_id: 'start',
  node_type: 'tamtree.manual_trigger',
  status: 'succeeded',
  output_ref: null,
  duration_ms: 12,
  error: null,
  tokens_in: 0,
  tokens_out: 0,
  cost_usd: 0,
  model: null,
  provider: null,
  started_at: null,
  finished_at: null,
  iteration: null,
  items_in: null,
  items_out: null,
  ports: null,
  variables: null,
  logs: null,
  ...overrides,
});

describe('runUsage', () => {
  const run = (over: Partial<Parameters<typeof runUsage>[0]> = {}) => ({
    status: 'succeeded',
    tokens_in: 0,
    tokens_out: 0,
    total_cost_usd: 0,
    ...over,
  });

  it('prefers the run row rollup once the run has ended', () => {
    const steps = [step({ tokens_in: 1, tokens_out: 1, cost_usd: 0.5 })];
    // The rollup disagrees with the steps on purpose: the server wins.
    expect(runUsage(run({ tokens_in: 120, tokens_out: 45, total_cost_usd: 0.31 }), steps)).toEqual({
      tokens: 165,
      cost: 0.31,
    });
  });

  it('sums the steps while the run is still going', () => {
    // `record_run_status` only rolls up in the terminal transition, so a
    // running run's row reads zero — trusting it would show "free" mid-flight.
    const steps = [
      step({ tokens_in: 100, tokens_out: 20, cost_usd: 0.02 }),
      step({ step_index: 1, node_id: 'b', tokens_in: 30, tokens_out: 10, cost_usd: 0.01 }),
    ];
    expect(runUsage(run({ status: 'running' }), steps)).toEqual({ tokens: 160, cost: 0.03 });
  });

  it('falls back to the steps when a finished run never rolled up', () => {
    const steps = [step({ tokens_in: 5, tokens_out: 5, cost_usd: 0.1 })];
    expect(runUsage(run(), steps)).toEqual({ tokens: 10, cost: 0.1 });
  });
});
