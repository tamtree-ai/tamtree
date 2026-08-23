/**
 * Phase 4 — the canvas actions a *tile* can start, handed down by context
 * rather than through node data.
 *
 * React Flow re-creates a node's `data` object on every graph edit, and the
 * tile is memoized against it; putting a callback in there would either defeat
 * the memo (a new function identity per render) or go stale (a captured one).
 * A context is read at render time by whichever tile is drawing, costs nothing
 * when unused, and keeps `TamtreeNodeData` what it says it is — data.
 */

import { createContext, useContext } from 'react';

export interface CanvasActions {
  /** T4.3 follow-on: open the add-step dialog with this step as the anchor, so
   *  the chosen node lands *after* it and wired to its main output. */
  onAddAfter?: (nodeId: string) => void;
  /** Open this step's panel: the pencil on the tile, and what a double-click
   *  does. The same select-then-reopen pair the canvas uses everywhere else, so
   *  there stays one way in. */
  onEditNode?: (nodeId: string) => void;
}

const CanvasActionsContext = createContext<CanvasActions>({});

export const CanvasActionsProvider = CanvasActionsContext.Provider;

export function useCanvasActions(): CanvasActions {
  return useContext(CanvasActionsContext);
}
