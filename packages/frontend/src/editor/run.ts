/**
 * Run progress over §17.4 SSE events (P2.6). `applyRunEvent` is a pure
 * reducer from the wire payloads to per-node run state — the canvas rings
 * and the output drawer both read from the resulting `RunProgress`. Only
 * the lifecycle events the editor renders are modelled; everything else
 * (think/act/observe/token…) passes through untouched until P4's chat panel.
 */

import type { RunStatus } from './types';

export interface NodeRunState {
  status: RunStatus;
  outputRef: string | null;
  durationMs: number | null;
  stepStatus: string | null;
}

export interface RunProgress {
  runId: string;
  status: 'running' | 'succeeded' | 'failed';
  nodes: Record<string, NodeRunState>;
  error: string | null;
}

/** §17.4 wire shapes, narrowed to the fields the editor consumes. */
interface StepStartPayload {
  event: 'step_start';
  step_id: string;
}
interface StepCompletePayload {
  event: 'step_complete';
  step_id: string;
  status: string;
  duration_ms: number;
  output_ref: string | null;
}
interface RunCompletePayload {
  event: 'run_complete';
  status: string;
}
interface RunFailedPayload {
  event: 'run_failed';
  error_code: string;
  message: string;
}
type KnownEvent = StepStartPayload | StepCompletePayload | RunCompletePayload | RunFailedPayload;

export function newRunProgress(runId: string): RunProgress {
  return { runId, status: 'running', nodes: {}, error: null };
}

function isKnownEvent(data: unknown): data is KnownEvent {
  return (
    typeof data === 'object' &&
    data !== null &&
    'event' in data &&
    ['step_start', 'step_complete', 'run_complete', 'run_failed'].includes(
      String((data as { event: unknown }).event),
    )
  );
}

/** Fold one SSE `data:` payload (already JSON-parsed) into the progress.
 *  Unknown events return the progress unchanged. */
export function applyRunEvent(progress: RunProgress, data: unknown): RunProgress {
  if (!isKnownEvent(data)) return progress;
  switch (data.event) {
    case 'step_start':
      return {
        ...progress,
        nodes: {
          ...progress.nodes,
          [data.step_id]: {
            status: 'running',
            outputRef: null,
            durationMs: null,
            stepStatus: null,
          },
        },
      };
    case 'step_complete':
      return {
        ...progress,
        nodes: {
          ...progress.nodes,
          [data.step_id]: {
            status: data.status === 'succeeded' ? 'succeeded' : 'failed',
            outputRef: data.output_ref,
            durationMs: data.duration_ms,
            stepStatus: data.status,
          },
        },
      };
    case 'run_complete':
      return { ...progress, status: data.status === 'succeeded' ? 'succeeded' : 'failed' };
    case 'run_failed':
      return { ...progress, status: 'failed', error: data.message };
  }
}

export const TERMINAL_RUN_STATUSES = new Set(['succeeded', 'failed']);
