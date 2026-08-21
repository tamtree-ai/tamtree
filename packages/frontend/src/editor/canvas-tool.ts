/**
 * canvas-tool — the three pointer modes and the gestures each one binds.
 *
 * This module reverses the 2026-08-05 "no hand tool" decision. That decision
 * kept the pointer as the canvas's one resting tool so a plain click on blank
 * canvas could deselect — which the inspector's empty state depends on — and
 * argued that a left-drag pan would take that away. It would not: React Flow
 * still fires `onPaneClick` on a zero-distance drag, so a *click* deselects
 * while a *drag* pans. What the old decision was really protecting is that
 * there was no way back to the pointer once panning became the default. A mode
 * you can return to is that way back, so the hand can now be the resting mode.
 *
 * The gesture table lives here as data rather than inline in the JSX so the
 * component, the `<ReactFlow>` props and the tests all read one source.
 */

export type CanvasTool = 'hand' | 'edit' | 'select';

/** D5 — hand every visit, deliberately not persisted. A pointer mode is a
 *  posture you take for the next minute, not a preference; `subflow-expansion`
 *  is the pattern if that is ever reversed, but do not pre-build it. */
export const DEFAULT_CANVAS_TOOL: CanvasTool = 'hand';

export const CANVAS_TOOLS: readonly CanvasTool[] = ['select', 'edit', 'hand'];

export interface ToolGestures {
  /** React Flow's `panOnDrag`. `true` = any button including left;
   *  `[1]` = middle only. */
  readonly panOnDrag: boolean | number[];
  readonly selectionOnDrag: boolean;
}

/** Middle mouse button — React Flow's button index for `panOnDrag`. */
const MIDDLE_BUTTON_ONLY = [1];

/**
 * `panOnDrag: true` and `selectionOnDrag` are mutually exclusive in React Flow:
 * with left-drag bound to panning there is no button left for the marquee. So
 * select mode pushes panning back onto the middle button. That is not a
 * workaround — it is the same trade every canvas tool makes.
 */
export function gesturesFor(tool: CanvasTool): ToolGestures {
  if (tool === 'select') return { panOnDrag: MIDDLE_BUTTON_ONLY, selectionOnDrag: true };
  return { panOnDrag: true, selectionOnDrag: false };
}

/** The single-key shortcut for each tool. No modifier, so `isEditableTarget`
 *  is the whole safety mechanism at the listener. */
const SHORTCUTS: Readonly<Record<string, CanvasTool>> = {
  KeyV: 'select',
  KeyE: 'edit',
  KeyH: 'hand',
};

/** The tool a `KeyboardEvent.code` selects, or null for every other key.
 *  Keyed on `code` rather than `key` so a non-QWERTY layout still reaches the
 *  same physical keys the tooltips name. */
export function toolForKeyCode(code: string): CanvasTool | null {
  return SHORTCUTS[code] ?? null;
}

export const TOOL_LABELS: Readonly<Record<CanvasTool, string>> = {
  select: 'Select',
  edit: 'Edit',
  hand: 'Hand',
};

export const TOOL_HINTS: Readonly<Record<CanvasTool, string>> = {
  select: 'Select (V) — drag a box to select several steps',
  edit: 'Edit (E) — click a step to open it, click its name to rename',
  hand: 'Hand (H) — drag anywhere to pan the canvas',
};
