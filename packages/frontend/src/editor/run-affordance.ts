/**
 * run-affordance — the editor header's run control, decided by flow type
 * (Task 1.1, DoD-2). A pipeline offers "Run draft" (POST …/test-run) — named
 * for what it runs, since the canvas is always the draft and never the live
 * version; a crew
 * has no test run — the backend 409s (studio.py) because crews execute through
 * conversations — so its control is "Try your crew", which focuses the always-mounted
 * crew chat panel instead of firing a run. The label is plain text: the icon is the
 * page's to render (lucide, like the pipeline's Play), never an emoji in the string.
 *
 * Pure so the branch is unit-testable without the page: the whole point is that
 * a crew editor can never reach `startTestRun` from a visible control.
 */

import type { FlowDefinition } from './types';

export type RunAffordanceKind = 'test_run' | 'test_chat';

export interface RunAffordance {
  kind: RunAffordanceKind;
  /** Whether the control accepts a click right now. */
  enabled: boolean;
  /** User-facing button label (plain language, IC6). */
  label: string;
}

export interface RunAffordanceState {
  /** A test run is in flight (pipeline only). */
  running?: boolean;
  /** The test-run mutation is pending its 202 (pipeline only). */
  pending?: boolean;
}

/**
 * The header run control for a flow. Crews always resolve to `test_chat`
 * (always enabled — focusing the chat input is never blocked); pipelines
 * resolve to `test_run`, disabled while a run is already pending or in flight.
 */
export function runAffordance(
  flowType: FlowDefinition['flow_type'],
  state: RunAffordanceState = {},
): RunAffordance {
  if (flowType === 'crew') {
    return { kind: 'test_chat', enabled: true, label: 'Try your crew' };
  }
  const busy = Boolean(state.running || state.pending);
  return { kind: 'test_run', enabled: !busy, label: 'Run draft' };
}
