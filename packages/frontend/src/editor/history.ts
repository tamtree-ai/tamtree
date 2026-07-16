/**
 * Canvas undo/redo (P10.22): a bounded, FE-only history of draft
 * `FlowDefinition` snapshots. The stack lives entirely in editor memory — it
 * is never persisted or sent to the server, and it is reset (`reset`) whenever
 * the draft is replaced from outside the local edit session (a fresh canvas
 * mount / flow load). Restoring a snapshot flows through the normal draft-save
 * path, so undo/redo add no new persistence surface.
 *
 * Push granularity is the caller's responsibility: the canvas dispatches
 * exactly one `commit` per user-visible mutation (add/delete node,
 * connect/disconnect, a drag coalesced on drag-end, a param field committed on
 * blur) and never on selection or viewport changes. `commit` is idempotent for
 * a byte-identical draft, so an echo of the current present is a no-op.
 */

import type { FlowDefinition } from './types';

/** Maximum number of undo steps kept; older entries are dropped. */
export const HISTORY_CAP = 100;

export interface HistoryState {
  /** Older snapshots, oldest first; `past[past.length - 1]` is the undo target. */
  past: FlowDefinition[];
  /** The draft currently on the canvas. */
  present: FlowDefinition;
  /** Undone snapshots, next-redo first. */
  future: FlowDefinition[];
}

export type HistoryAction =
  | { type: 'commit'; definition: FlowDefinition }
  | { type: 'undo' }
  | { type: 'redo' }
  | { type: 'reset'; definition: FlowDefinition };

/** Structural equality over two draft snapshots. Both are produced by the same
 *  serializer (`graphToFlow`), so key order is stable and a JSON compare is a
 *  faithful "did anything the user can see change?" test. */
function sameDraft(a: FlowDefinition, b: FlowDefinition): boolean {
  return JSON.stringify(a) === JSON.stringify(b);
}

function capPast(past: FlowDefinition[]): FlowDefinition[] {
  const overflow = past.length - HISTORY_CAP;
  return overflow > 0 ? past.slice(overflow) : past;
}

export function initHistory(definition: FlowDefinition): HistoryState {
  return { past: [], present: definition, future: [] };
}

export function historyReducer(state: HistoryState, action: HistoryAction): HistoryState {
  switch (action.type) {
    case 'reset':
      return { past: [], present: action.definition, future: [] };
    case 'commit': {
      if (sameDraft(action.definition, state.present)) return state;
      return {
        past: capPast([...state.past, state.present]),
        present: action.definition,
        future: [],
      };
    }
    case 'undo': {
      if (state.past.length === 0) return state;
      const present = state.past[state.past.length - 1]!;
      return {
        past: state.past.slice(0, -1),
        present,
        future: [state.present, ...state.future],
      };
    }
    case 'redo': {
      if (state.future.length === 0) return state;
      const [present, ...future] = state.future;
      return { past: capPast([...state.past, state.present]), present: present!, future };
    }
    default:
      return state;
  }
}

export const canUndo = (state: HistoryState): boolean => state.past.length > 0;
export const canRedo = (state: HistoryState): boolean => state.future.length > 0;
