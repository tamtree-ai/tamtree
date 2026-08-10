/**
 * The header's run readout: `12s · 3 of 5 steps`.
 *
 * It used to say "Running…", which is the one thing the reader already knew.
 * What they actually want during a run is how long it has been and how far it
 * has got — and both are things we can state as facts (see `run-progress.ts`
 * for why a percentage is not).
 *
 * The seconds tick while the run is in flight, and stop the moment it ends: a
 * finished run's elapsed time is a fixed number, and a still-counting clock on
 * a finished run would be actively wrong.
 */

import { useEffect, useState } from 'react';

import { runSummary } from './run-progress';
import type { RunProgress } from './run';

const CHIP: Record<RunProgress['status'], string> = {
  running: 'bg-running-soft text-running-ink',
  succeeded: 'bg-good-soft text-good-ink',
  failed: 'bg-critical-soft text-critical-ink',
  // Neutral, not critical: a stopped run is not a fault — see `run.ts`'s
  // `run_complete` reducer.
  cancelled: 'bg-surface-2 text-ink-2',
};

export interface RunChipProps {
  progress: RunProgress;
}

export function RunChip({ progress }: RunChipProps) {
  const running = progress.status === 'running';
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    if (!running) return;
    // One second is the resolution the label is formatted at, so anything
    // faster is work nobody can see.
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [running]);

  // `runSummary` freezes on `progress.endedAt`, so `now` only matters while
  // the run is actually in flight.
  const summary = runSummary(progress, progress.totalSteps, progress.startedAt, now);

  return (
    <span
      role="status"
      className={`rounded-full px-2 py-0.5 text-[12px] font-semibold tabular-nums ${CHIP[progress.status]}`}
    >
      {summary.label}
    </span>
  );
}
