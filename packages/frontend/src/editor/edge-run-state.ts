/**
 * What a run has done to each edge.
 *
 * Pure, and the single source of truth for it — `DataEdge` renders whatever it
 * is told, and this decides. Keeping the rule here (rather than inside the
 * component) is what stops the edges and the tiles telling different stories
 * about the same run.
 *
 * The rules, and why:
 *
 * - **flowing** — the target step is running *now*. This is the edge the eye
 *   should follow, so it gets the brand colour and the dash animation.
 * - **done** — the source finished and the target has started. Both halves
 *   matter: a finished source alone proves nothing about *this* edge, because
 *   an If has two outputs and data went down exactly one of them. Requiring the
 *   target to have started is what makes a branch honest.
 * - **untaken** — the run has touched this graph, the source finished, and the
 *   target never started. That is the branch not taken; dimming it is what
 *   makes the taken path readable.
 * - **idle** — anything else, including every edge before a run starts.
 */

import type { NodeRunState } from './run';
import type { RunStatus } from './types';

export type EdgeRunState = 'idle' | 'done' | 'flowing' | 'untaken';

interface EdgeEnds {
  source: string;
  target: string;
}

/**
 * @param nodes  per-node run state, keyed by node id (`RunProgress.nodes`).
 *               Pass `undefined` when no run is in flight.
 */
export function edgeRunState(
  edge: EdgeEnds,
  nodes: Record<string, NodeRunState> | undefined,
): EdgeRunState {
  if (!nodes) return 'idle';
  const source: RunStatus | undefined = nodes[edge.source]?.status;
  const target: RunStatus | undefined = nodes[edge.target]?.status;

  if (target === 'running') return 'flowing';
  if (!source || source === 'running') return 'idle';
  // The source reached a terminal state.
  if (target) return source === 'succeeded' ? 'done' : 'idle';
  // Source finished, target never started: the branch not taken. Only claim
  // that once the source actually *succeeded* — if it failed, nothing
  // downstream was ever going to run and dimming would blame the wrong edge.
  return source === 'succeeded' ? 'untaken' : 'idle';
}

/** The chip an edge carries, or undefined. `main` is the default port and
 *  naming it on every edge would be noise; anything else is a real choice the
 *  flow made (an If's `true`/`false`, a Switch's case) and belongs on canvas. */
export function edgePortLabel(sourceHandle: string | null | undefined): string | undefined {
  if (!sourceHandle) return undefined;
  const name = sourceHandle.startsWith('out-') ? sourceHandle.slice(4) : sourceHandle;
  return name && name !== 'main' ? name : undefined;
}
