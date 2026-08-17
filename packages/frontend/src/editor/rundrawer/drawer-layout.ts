/**
 * How much room the run drawer takes, and where it is mounted to take it.
 *
 * The drawer is a **row of the canvas column**, not a sheet over the graph —
 * the same decision the inspector made when it stopped being an overlay. A run
 * view laid on top of the workflow makes inspecting a run feel like leaving the
 * flow, and the run is the flow: you read the tree to decide which step to open
 * next, and the graph has to still be there when you do.
 *
 * Three modes, and the third is the exception that proves the rule:
 *
 * - **collapsed** — a header bar and nothing else. The run is still there, one
 *   click away, and the canvas has the rest.
 * - **docked** — the default. A real row, drag-resizable by its top edge, its
 *   height remembered.
 * - **expanded** — the whole workspace, canvas and side panel included, for
 *   reading a large run. Deliberately **not** remembered: it is a mode you
 *   enter to look at something and leave when you have looked, and a drawer
 *   that opened full-screen tomorrow because you opened it full-screen today
 *   would be memory that is worse than none (`editor-prefs.ts`'s rule).
 *
 * Pure numbers and one predicate, so the sizing can be tested without mounting
 * anything and the component below is left with only rendering to get wrong.
 */

export type RunDrawerMode = 'collapsed' | 'docked' | 'expanded';

/** The header alone, with the body clipped to nothing. Tall enough for a 24px
 *  control with 7px of air either side — the smallest bar that does not read as
 *  a scrollbar. */
export const DRAWER_COLLAPSED_PX = 38;

/** The opening height: about a third of a laptop's editor, which shows roughly
 *  eight tree rows and the detail pane's first answer beside them. Enough to be
 *  useful unaided, small enough that the canvas is still the larger thing. */
export const DRAWER_DEFAULT_PX = 270;

/** The floor is the header plus ~three rows: below that the tree stops being a
 *  tree and the drag has quietly become a collapse, which is what the collapse
 *  control is for. */
export const DRAWER_MIN_PX = 140;

/** The ceiling is a share of the viewport, not a constant: 75% of a short
 *  laptop and 75% of a tall desktop are both "most of the screen, with the
 *  canvas still visible above", where a fixed 700px is a suggestion on one and
 *  the whole window on the other. Past this, expanded mode is the honest
 *  answer, and it is one key away. */
export const DRAWER_MAX_VH = 0.75;

export function drawerMaxPx(viewportHeight: number): number {
  // Never below the floor: on a very short window the clamp would otherwise
  // invert itself and the drawer would refuse every height.
  return Math.max(DRAWER_MIN_PX, Math.round(viewportHeight * DRAWER_MAX_VH));
}

/** A height the drawer is allowed to have. Anything out of range is pulled to
 *  the nearest bound rather than rejected — a remembered height from a taller
 *  window must still open something. */
export function clampDrawerHeight(height: number, viewportHeight: number): number {
  if (!Number.isFinite(height)) return DRAWER_DEFAULT_PX;
  return Math.min(drawerMaxPx(viewportHeight), Math.max(DRAWER_MIN_PX, Math.round(height)));
}

/**
 * The height the drawer occupies in the canvas column for a given mode.
 *
 * `expanded` returns the collapsed height because in that mode the drawer is
 * not in the column at all — it is mounted over the whole editor (see
 * `isOverlayMode`) and the column keeps a header-sized stub so the canvas does
 * not reflow behind it and reflow back on the way out.
 */
export function drawerRowHeight(mode: RunDrawerMode, height: number): number {
  return mode === 'docked' ? height : DRAWER_COLLAPSED_PX;
}

/** Whether the drawer is mounted over the editor rather than inside the canvas
 *  column. The two placements are the whole reason this is a function and not a
 *  comparison inline: the caller has to pick a mount point *and* a size, and
 *  those two answers must never disagree. */
export function isOverlayMode(mode: RunDrawerMode): boolean {
  return mode === 'expanded';
}

/**
 * The height a drag on the top edge asks for.
 *
 * The grip is at the drawer's *top*, so dragging up makes it taller: the delta
 * is subtracted, not added. Getting this backwards is the classic bottom-drawer
 * resize bug, and it is worth a named function and a test rather than a sign
 * buried in a pointer handler.
 */
export function heightFromDrag(startHeight: number, startY: number, currentY: number): number {
  return startHeight + (startY - currentY);
}

/** What the next `F`/toggle press should do. Expanded goes back to docked, and
 *  a collapsed drawer expands rather than merely docking — you pressed the
 *  key that means "show me this", so show it. */
export function toggleExpanded(mode: RunDrawerMode): RunDrawerMode {
  return mode === 'expanded' ? 'docked' : 'expanded';
}
