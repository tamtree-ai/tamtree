/**
 * The editor's keyboard rules, in one place (E6).
 *
 * Two things live here, and they are here for the same reason: both are rules
 * about *the editor as a whole*, and both were previously decided independently
 * by whichever component happened to be listening.
 *
 * ## The modifier vocabulary
 *
 * Every editor-wide shortcut is a modifier chord, bound on `document`, and
 * chosen so it survives a focused text field — the editor autofocuses the
 * inspector the moment you select a step, so a bare letter is dead in exactly
 * the state you most want it (D4, 2026-08-17).
 *
 * | Chord | Does | Owner |
 * |---|---|---|
 * | `⌘Z` / `⌘⇧Z` / `⌘Y` | Undo / redo the graph | `FlowCanvas` |
 * | `⌘K` | Command palette | `CommandPalette` |
 * | `⌘\` | Toggle the side dock | `FlowCanvas` (T4.4) |
 * | `⌘.` | Focus mode | `FlowEditorPage` (T4.7) |
 * | `⌘⇧F` | Expand / restore the run drawer | `FlowCanvas` (D4) |
 * | `Esc` | Dismiss the topmost transient layer | here |
 *
 * `⌘E` is **reserved** for the code workspace and is deliberately unbound until
 * C3 builds one: a chord that toggles a surface which does not exist is a
 * keystroke that does nothing, which is worse than a keystroke nobody knows.
 * Anything adding a chord adds a row above first — a vocabulary is only a
 * vocabulary while there is one list of it.
 *
 * ## The one Esc rule
 *
 * Escape dismisses **the topmost transient thing, and nothing else**. Before
 * this module that order was implied by three independent listeners
 * (`FlowCanvas`, `StepPanelHeader`, `CodeGenSection`) plus `dialog-stack`, none
 * of which could see the others — so an Escape pressed while renaming a step
 * reverted the name *and* collapsed the run drawer, one press undoing two
 * layers.
 *
 * `ESCAPE_ORDER` is that order, written down once. A layer's handler is also
 * its own liveness test — it returns `true` if it had something to dismiss and
 * `false` if it did not, and the chain stops at the first `true`. Splitting
 * that into an `isActive` predicate and a `dismiss` action would be two places
 * to get the same fact right, and `useRunDrawer.collapseOverlay` was already
 * written to this shape.
 *
 * ### The layer that is not here: a focused text field
 *
 * A first cut gave the chain a `field` layer above everything else — Escape in
 * a text surface blurs it, and only a second press reaches the editor, the way
 * most text editors behave. The browser threw it out (`run-drawer.spec.ts`).
 *
 * Selecting a step **autofocuses the inspector** — this is D4's whole finding —
 * so a blur-first rule meant that in the editor's most common state the first
 * Escape did nothing anyone could see: focus quietly left a field the user had
 * never typed in, and the drawer they pressed the key to close stayed open. A
 * dead keypress is a worse bug than the one the layer was there to prevent.
 *
 * So Escape belongs to the editor, and a field that means something by it says
 * so the standard way — `preventDefault`. Two do
 * (`StepPanelHeader`'s rename, `FlowEditorPage`'s title, `CodeGenSection`),
 * because in each the key means "revert", and reverting must not be reachable
 * from anywhere else on the screen.
 */

import { useEffect, useRef } from 'react';

import { isDialogOpen } from '../lib/dialog-stack';

/** Input types that hold no text, so they have no undo stack of their own to
 *  protect. A checkbox is the one that matters: the member inspector's tools and
 *  skills pickers leave one focused after a toggle, and treating that as "the
 *  browser will handle undo" made ⌘Z silently do nothing right after the edit
 *  the user would most want to take back (found in a real browser, CW-MC 1.3). */
const TEXTLESS_INPUT_TYPES = new Set([
  'checkbox',
  'radio',
  'button',
  'submit',
  'reset',
  'range',
  'color',
  'file',
]);

/** True when a keystroke landed inside something that owns its own text undo —
 * a text field, a contentEditable (PillInput), or a CodeMirror surface (the ƒx
 * expression editors). Canvas undo/redo must never intercept those keys. */
export function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  if (tag === 'INPUT') return !TEXTLESS_INPUT_TYPES.has((target as HTMLInputElement).type);
  if (tag === 'TEXTAREA' || tag === 'SELECT') return true;
  if (target.isContentEditable) return true;
  return target.closest('[contenteditable="true"], .cm-editor') !== null;
}

/**
 * The layers Escape can dismiss, shallowest first.
 *
 * - **`menu`** — the canvas right-click menu. A popup over everything else, and
 *   a menu only a click can dismiss is a trap for keyboard users.
 * - **`code-workspace`** — C3's full-height code surface. Unbound until it
 *   exists.
 * - **`expanded-drawer`** — the run drawer over the whole editor, back to
 *   docked. Never further: collapsing a drawer you opened to read is not what
 *   the key was pressed for.
 * - **`selection`** — deselect the step, which closes the inspector with it.
 * - **`proposal`** — B1's proposed diff, discarded. Deliberately **last**: it
 *   is the only layer whose dismissal destroys work, so Escape reaches it only
 *   once every cheap thing is already gone.
 */
export const ESCAPE_ORDER = [
  'menu',
  'code-workspace',
  'expanded-drawer',
  'selection',
  'proposal',
] as const;

export type EscapeLayer = (typeof ESCAPE_ORDER)[number];

/** Dismisses this layer if it is showing, and reports whether it was. Must be
 *  side-effect free when it returns `false` — the chain calls handlers to ask. */
export type EscapeHandler = () => boolean;

export type EscapeHandlers = Partial<Record<EscapeLayer, EscapeHandler>>;

/**
 * Walk the chain, dismissing the first layer that has anything to dismiss.
 *
 * Returns the layer that handled the press, or `null` when nothing did — a
 * press that dismissed nothing must not be swallowed, so the caller can leave
 * `preventDefault` alone and let the browser have it.
 */
export function runEscapeChain(handlers: EscapeHandlers): EscapeLayer | null {
  for (const layer of ESCAPE_ORDER) {
    if (handlers[layer]?.() === true) return layer;
  }
  return null;
}

/**
 * Bind the editor's Escape chain for as long as the component is mounted.
 *
 * Two things it refuses to act on, both of them "someone else already owns this
 * press":
 *
 * - **`defaultPrevented`** — a field-level handler that consumed Escape (the
 *   rename inputs reverting, `CodeGenSection` closing) calls `preventDefault`,
 *   and that is the contract for opting out. Anything that wants Escape to stop
 *   at it says so the standard way rather than by being listened to first, and
 *   this is the *only* protection a text field gets (see the note above).
 * - **An open dialog** — `dialog-stack` closes the topmost modal on its own
 *   `window` listener, which runs *after* this one. Without standing down, a
 *   single Escape under a modal would close the modal and collapse the drawer
 *   behind it.
 */
export function useEscapeChain(handlers: EscapeHandlers): void {
  // Handlers close over per-render state, so they are read through a ref: the
  // listener binds once and a stale closure here would dismiss a layer using
  // last render's idea of whether it was showing.
  const latest = useRef(handlers);
  latest.current = handlers;

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== 'Escape' || event.defaultPrevented) return;
      if (isDialogOpen()) return;
      const handled = runEscapeChain(latest.current);
      if (handled) event.preventDefault();
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, []);
}
