/**
 * What a run parked on `tamtree.approval` is asking, read off its persisted
 * trace.
 *
 * Extracted from `pages/RunDetailPage.tsx` so the workflow editor's run drawer
 * can mount the same reader over the same query. Two readers of one gate is how
 * two surfaces end up disagreeing about whether it has been answered.
 *
 * **Read from the trace, not from the stream.** A run can sit parked for a day,
 * and whoever eventually opens it was almost certainly not watching the stream
 * when it parked — the editor has the harder version of the same problem, since
 * it can pin a run it never streamed at all. The stream's `awaiting_human` frame
 * only invalidates this query; it never feeds a second reader.
 */

import type { RunEventOut, StudioRun } from './flows';

/** What a parked run is asking, read off the §17.4 `awaiting_human` frame. */
export interface PendingApproval {
  nodeId: string;
  title: string;
  message: string;
  /**
   * The `run_steps` row the gate is parked on — what lets a caller select the
   * gate's row in a tree, or its tile on a canvas. Always present in practice:
   * `park_for_approval` writes the step row before it publishes the frame.
   */
  stepId: string;
  /**
   * How many items the gate is holding. A gate over one item and a gate over
   * four hundred are different decisions, and the payload has said so all
   * along. `null` where the engine sent no count.
   */
  itemsCount: number | null;
}

/**
 * The gate a run is currently parked on, or null.
 *
 * The last frame wins: a flow with two gates parks on each in turn.
 */
export function pendingApproval(
  run: Pick<StudioRun, 'status'>,
  events: RunEventOut[],
): PendingApproval | null {
  if (run.status !== 'awaiting_human') return null;
  for (let i = events.length - 1; i >= 0; i -= 1) {
    const { event, payload } = events[i];
    if (event !== 'awaiting_human' || payload.kind !== 'approval') continue;
    const detail = (payload.payload ?? {}) as Record<string, unknown>;
    const nodeId = typeof detail.node_id === 'string' ? detail.node_id : '';
    if (!nodeId) continue; // a crew's gate — answered through its conversation
    const items = detail.items_count;
    return {
      nodeId,
      title: typeof payload.prompt === 'string' ? payload.prompt : 'Approval needed',
      message: typeof detail.message === 'string' ? detail.message : '',
      stepId: typeof detail.step_id === 'string' ? detail.step_id : nodeId,
      itemsCount: typeof items === 'number' && Number.isFinite(items) ? items : null,
    };
  }
  return null;
}
