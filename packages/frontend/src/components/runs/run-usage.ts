/**
 * What a run cost, from whichever of the two sources is currently true.
 *
 * The run row's rollup is server truth, and it is **only written in the
 * terminal transition** — so a run that is still going reports zeros on its own
 * record while its steps are already spending money. Summing the steps we have
 * is the honest answer until the authoritative total lands, and switching to
 * that total when it does is what stops a finished run's cost drifting from
 * `/runs`.
 *
 * Lifted out of `RunDetailPage` unchanged rather than reimplemented in the
 * editor's drawer. It is the one piece of real arithmetic on that page, and a
 * second copy is exactly where the two surfaces would first disagree about a
 * live run — `01-gap-analysis.md` §2.3 names this extraction as the work item
 * behind half its list.
 */

import type { StepOut, StudioRun } from '../../lib/flows';

/** A run that has stopped moving. `awaiting_human` is not here on purpose: a
 *  parked run is still going, and its steps are still the better sum. */
export const TERMINAL_RUN = new Set(['succeeded', 'failed', 'cancelled']);

export interface RunUsage {
  tokens: number;
  cost: number;
}

export function runUsage(
  run: Pick<StudioRun, 'tokens_in' | 'tokens_out' | 'total_cost_usd' | 'status'>,
  steps: readonly StepOut[],
): RunUsage {
  if (TERMINAL_RUN.has(run.status) && (run.tokens_in || run.tokens_out || run.total_cost_usd)) {
    return { tokens: run.tokens_in + run.tokens_out, cost: run.total_cost_usd };
  }
  return {
    tokens: steps.reduce((sum, step) => sum + step.tokens_in + step.tokens_out, 0),
    cost: steps.reduce((sum, step) => sum + step.cost_usd, 0),
  };
}
