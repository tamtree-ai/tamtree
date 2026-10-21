/**
 * Step Workbench 8.4 (G11): how far building has got, step by step.
 *
 * A step is **tested** when its newest attempt (D11) or the run on screen
 * shows it succeeding, **failed** when that showed it failing, **stale** when
 * it was edited since (6.1), and **untested** otherwise. A side-effecting step
 * whose every test was a dry run is flagged for the publish preflight: it has
 * never actually sent.
 */
import type { Attempt } from './steppanel/attempts';

export type BuildState = 'tested' | 'stale' | 'untested' | 'failed';

export interface StepEvidence {
  id: string;
  /** The newest attempt, if any (session memory). */
  attempts: readonly Attempt[];
  /** The step's status in the run on screen. */
  runStatus?: string;
  /** Edited since the run on screen. */
  changed: boolean;
  sideEffecting: boolean;
  /** A live run of it is on screen (it really sent, at least once). */
  ranLive?: boolean;
}

export function buildState(step: StepEvidence): BuildState {
  if (step.changed && step.attempts.length === 0) return 'stale';
  const latest = step.attempts[0]?.result.status ?? step.runStatus;
  if (latest === 'succeeded') return 'tested';
  if (latest === 'failed') return 'failed';
  return 'untested';
}

export interface BuildProgress {
  states: Record<string, BuildState>;
  tested: number;
  total: number;
  untested: string[];
  stale: string[];
  failed: string[];
  /** Side-effecting steps tested only as dry runs (8.4 publish preflight). */
  onlyDryRun: string[];
}

export function buildProgress(steps: readonly StepEvidence[]): BuildProgress {
  const states: Record<string, BuildState> = {};
  for (const step of steps) states[step.id] = buildState(step);
  const pick = (state: BuildState) => steps.filter((step) => states[step.id] === state).map((step) => step.id);
  return {
    states,
    tested: pick('tested').length,
    total: steps.length,
    untested: pick('untested'),
    stale: pick('stale'),
    failed: pick('failed'),
    onlyDryRun: steps
      .filter(
        (step) =>
          step.sideEffecting &&
          !step.ranLive &&
          step.attempts.length > 0 &&
          step.attempts.every((attempt) => attempt.result.dry_run),
      )
      .map((step) => step.id),
  };
}
