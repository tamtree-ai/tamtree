/**
 * What the editor remembers about how you like it (phase-4 T4.4, T4.7).
 *
 * Two preferences, two different scopes, and the difference is deliberate:
 *
 * - **The composer dock** is per user. Whether you want the AI composer beside
 *   your canvas is a fact about you, not about a workflow, and re-collapsing it
 *   on every flow you open would be the kind of memory that is worse than none.
 *   It opens on a first visit so the composer is discoverable, then obeys you.
 * - **Focus mode** is per user *per flow*. A twelve-step pipeline you are
 *   drafting wants the whole screen; a two-step flow you keep publishing wants
 *   the toolbar. Which one you are looking at is the thing that decides, so the
 *   flow id is part of the key.
 *
 * Both reads and writes are guarded: `localStorage` throws rather than returning
 * null under blocked cookies and in private-mode Safari, and a remembered
 * preference is worth less than an editor that renders (the `lib/list-view.ts`
 * rule, same reasoning).
 */

import { useCallback, useState } from 'react';

const DOCK_KEY = 'tamtree.editor.dock';
const FOCUS_PREFIX = 'tamtree.editor.focus.';

/**
 * Focus mode is the **landing state** (user decision, 2026-08-14, overriding
 * the plan's I6 recommendation). Opening a workflow gives you the canvas and
 * two floating pills; ⌘. brings the chrome back, and that choice sticks for
 * this flow.
 *
 * The I6 objection — that Publish, run state and autosave lose their home — is
 * answered by floating that cluster rather than hiding it, not by keeping a
 * 46px band reserved for it at all times.
 */
export const FOCUS_MODE_DEFAULT = true;

function read(key: string, fallback: boolean): boolean {
  try {
    const value = localStorage.getItem(key);
    return value === null ? fallback : value === '1';
  } catch {
    return fallback;
  }
}

function write(key: string, value: boolean): void {
  try {
    localStorage.setItem(key, value ? '1' : '0');
  } catch {
    // storage unavailable: the choice still applies for this editor session
  }
}

/** Whether the composer/inspector dock is open. Open on a first visit. */
export function readDockOpen(): boolean {
  return read(DOCK_KEY, true);
}

export function writeDockOpen(open: boolean): void {
  write(DOCK_KEY, open);
}

/** Whether this flow opens in focus mode. */
export function readFocusMode(flowId: string): boolean {
  return read(`${FOCUS_PREFIX}${flowId}`, FOCUS_MODE_DEFAULT);
}

export function writeFocusMode(flowId: string, focus: boolean): void {
  write(`${FOCUS_PREFIX}${flowId}`, focus);
}

/** The dock's open state, remembered. */
export function useDockOpen(): [boolean, (open: boolean) => void] {
  const [open, setOpenState] = useState<boolean>(() => readDockOpen());
  const setOpen = useCallback((next: boolean) => {
    setOpenState(next);
    writeDockOpen(next);
  }, []);
  return [open, setOpen];
}

/**
 * Focus mode for one flow, remembered.
 *
 * Keyed on `flowId` through a lazy initialiser *and* a stored id: the editor
 * does not remount between workflows (composing navigates editor→editor on the
 * same route), so a `useState` initialiser alone would leave the second flow
 * wearing the first one's preference. Re-reading during render when the id
 * changes is the same shape `EditorSidePanel` uses for `selectedId`.
 */
export function useFocusMode(flowId: string): [boolean, (focus: boolean) => void] {
  const [state, setState] = useState<{ flowId: string; focus: boolean }>(() => ({
    flowId,
    focus: readFocusMode(flowId),
  }));
  if (state.flowId !== flowId) {
    setState({ flowId, focus: readFocusMode(flowId) });
  }
  const setFocus = useCallback(
    (next: boolean) => {
      setState({ flowId, focus: next });
      writeFocusMode(flowId, next);
    },
    [flowId],
  );
  return [state.flowId === flowId ? state.focus : readFocusMode(flowId), setFocus];
}
