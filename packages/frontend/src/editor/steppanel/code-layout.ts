/**
 * C3 — how much room the Code step's editor takes, in the panel and in the
 * workspace.
 *
 * Two sizes live here, and they are different kinds of thing:
 *
 * - **The in-panel height** is a number of pixels, dragged by the editor's
 *   bottom edge and remembered per user. Ten visible lines is the default
 *   because that is roughly the size of the function people actually write in a
 *   Code step; the old editor was capped at 340px of scroll with no way to say
 *   otherwise, which is fine for a three-line transform and a keyhole for
 *   anything longer.
 * - **The workspace split** is a percentage, because the workspace fills the
 *   editor and a pixel width dragged on a 27" monitor is a code column that has
 *   swallowed the data pane on a laptop. Percentages survive the move; pixels
 *   do not.
 *
 * Pure numbers and clamps, so the sizing is testable without mounting an
 * editor — the same split `drawer-layout.ts` makes, for the same reason.
 */

/** The floor. Four visible lines: below that the gutter and the status bar cost
 *  more than the code they frame, and the drag has quietly become a collapse —
 *  which is not what this grip is for. */
export const CODE_MIN_PX = 120;

/** The opening height, ~10 visible lines at the editor's 12.5px/1.6 metrics.
 *  C3's stated minimum, and it is the *default* rather than the floor: a person
 *  who wants four lines can drag to four. */
export const CODE_DEFAULT_PX = 240;

/** The ceiling. Past this the panel is all editor and the fields the code reads
 *  — input data, packages, limits — are off the bottom of a laptop screen. The
 *  answer to "I need more room than this" is the workspace (⌘E), which is why
 *  the button for it sits in the status bar. */
export const CODE_MAX_PX = 620;

/** Keep a height inside the drag bounds. Also the guard on what comes back from
 *  storage: a remembered 900px must still open something on a laptop. */
export function clampCodeHeight(height: number): number {
  if (!Number.isFinite(height)) return CODE_DEFAULT_PX;
  return Math.min(CODE_MAX_PX, Math.max(CODE_MIN_PX, Math.round(height)));
}

/** The height a drag on the **bottom** edge lands on: down is taller, which is
 *  the opposite of the run drawer's top-edge grip and the reason this is not
 *  shared with it. */
export function codeHeightFromDrag(startHeight: number, startY: number, currentY: number): number {
  return clampCodeHeight(startHeight + (currentY - startY));
}

/** How much of the workspace the code column takes, as a percentage of the
 *  width. Just over half: the code is what you are writing, the data is what
 *  you are checking it against, and a 50/50 split makes the reader decide which
 *  of two equal columns is the subject. */
export const SPLIT_DEFAULT_PCT = 58;

/** Bounds on the split. A column under 25% is too narrow to read code *or* a
 *  table in, and both sides of this workspace are one of those. */
export const SPLIT_MIN_PCT = 25;
export const SPLIT_MAX_PCT = 75;

export function clampSplit(pct: number): number {
  if (!Number.isFinite(pct)) return SPLIT_DEFAULT_PCT;
  return Math.min(SPLIT_MAX_PCT, Math.max(SPLIT_MIN_PCT, Math.round(pct)));
}

/** The split a drag lands on, given where the pointer is inside the workspace.
 *  Takes the container's own geometry rather than a viewport width: the
 *  workspace is mounted against the editor grid, which is not the window. */
export function splitFromDrag(clientX: number, left: number, width: number): number {
  if (width <= 0) return SPLIT_DEFAULT_PCT;
  return clampSplit(((clientX - left) / width) * 100);
}
