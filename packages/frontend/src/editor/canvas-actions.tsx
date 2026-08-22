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

import { DEFAULT_CANVAS_TOOL } from './canvas-tool';
import type { CanvasTool } from './canvas-tool';

export interface CanvasActions {
  /** T4.3 follow-on: open the add-step dialog with this step as the anchor, so
   *  the chosen node lands *after* it and wired to its main output. */
  onAddAfter?: (nodeId: string) => void;
  /** The pointer mode. A tile needs it for exactly one thing — whether its name
   *  is editable in place — and it arrives here rather than in node data
   *  because a mode switch would otherwise rewrite every node's `data` object
   *  and re-run every memo on the canvas. */
  tool?: CanvasTool;
  /** Open this step's panel: the pencil on the tile, and what a double-click
   *  does. The same select-then-reopen pair the canvas uses everywhere else, so
   *  there stays one way in. */
  onEditNode?: (nodeId: string) => void;
  /** Commit an inline rename of `nodeId`. Routed to the same body the panel's
   *  rename box uses — a step's id *is* its name, so this is a refactor, and
   *  two implementations of it is how one of them misses a reference. */
  onRenameNode?: (nodeId: string, nextId: string) => void;
  /** CF1.4: open the crew catalogue from the dashed ghost that stands where a
   *  crew's first member will. The pill in the corner does the same thing —
   *  this is the ghost's own click, and it is here rather than in node data
   *  for the reason at the top of this file. */
  onAddCrewMember?: () => void;
  /** Why a proposed inline name is refused, or null. The tile shows the same
   *  sentence the panel does rather than inventing its own. */
  renameProblem?: (nodeId: string, nextId: string) => string | null;
}

const CanvasActionsContext = createContext<CanvasActions>({});

export const CanvasActionsProvider = CanvasActionsContext.Provider;

export function useCanvasActions(): CanvasActions {
  return useContext(CanvasActionsContext);
}

/** The pointer mode, defaulted — a tile rendered outside a canvas (a test, a
 *  storybook) is in the resting mode, not in an undefined one. */
export function useCanvasTool(): CanvasTool {
  return useContext(CanvasActionsContext).tool ?? DEFAULT_CANVAS_TOOL;
}
