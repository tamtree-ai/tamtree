/**
 * The run drawer's mode and height, owned by the editor rather than the drawer.
 *
 * State lives here and not inside `RunDrawer` because the drawer has **two
 * mount points**: docked, it is a row of the canvas column; expanded, it is
 * mounted over the whole editor grid so it can cover the side panel too. Those
 * are different places in the tree, so the component unmounts when the mode
 * changes — and anything it held would go with it. Hoisting the state is what
 * makes the two placements one drawer instead of two that look alike.
 */

import { useCallback, useEffect, useRef, useState } from 'react';

import { clearDrawerHeight, readDrawerHeight, useLayoutReset, writeDrawerHeight } from '../editor-prefs';
import {
  clampDrawerHeight,
  defaultDrawerHeight,
  heightFromDrag,
  toggleExpanded,
  type RunDrawerMode,
} from './drawer-layout';

export interface RunDrawerState {
  mode: RunDrawerMode;
  /** The docked height in px, already clamped to this viewport. */
  height: number;
  setMode: (mode: RunDrawerMode) => void;
  /** `F`'s action: expanded ⇄ docked. */
  toggleExpand: () => void;
  /** Leave expanded without changing anything else — what `Esc` does. Returns
   *  whether it had anything to do, so the editor's escape chain can fall
   *  through to the next handler when it did not. */
  collapseOverlay: () => boolean;
  /** Docked, at the opening height, with the remembered one forgotten (E6) —
   *  what a double-click on the grip does, and **Reset layout** with it. */
  resetLayout: () => void;
  /** Begin a drag on the drawer's top edge. Owns the pointer until release. */
  startResize: (event: React.PointerEvent) => void;
  resizing: boolean;
}

function viewportHeight(): number {
  return typeof window === 'undefined' ? 900 : window.innerHeight;
}

export function useRunDrawer(
  initialMode: RunDrawerMode = 'docked',
  /** F1: the drawer will read a conversation (a crew), so it opens taller. A
   *  height the reader dragged to still wins: it is remembered, and this is
   *  only the default it replaces. */
  { conversation = false }: { conversation?: boolean } = {},
): RunDrawerState {
  const [mode, setMode] = useState<RunDrawerMode>(initialMode);
  const [dragged, setDragged] = useState<boolean>(() => readDrawerHeight() !== null);
  const [stored, setHeight] = useState<number>(() =>
    clampDrawerHeight(readDrawerHeight() ?? defaultDrawerHeight(viewportHeight()), viewportHeight()),
  );
  // Undragged, the height is the default for what the drawer reads, worked out
  // per render so a crew loaded after mount still opens tall.
  const [viewport, setViewport] = useState<number>(viewportHeight);
  const height = dragged ? stored : defaultDrawerHeight(viewport, conversation);
  const [resizing, setResizing] = useState(false);
  // The drag's origin. A ref, not state: it is read by pointer handlers that
  // must not re-run on every move, and re-rendering per pixel of a resize is
  // how a smooth drag becomes a stuttering one.
  const drag = useRef<{ startY: number; startHeight: number } | null>(null);
  // The latest height, for the one thing that needs to read it outside render:
  // the write on pointer-up. Doing that inside a `setHeight` updater would put
  // a side effect in a function React is free to call twice (and does, under
  // StrictMode) — a double write here is harmless, but the habit is not.
  const latestHeight = useRef(height);
  latestHeight.current = height;

  // A window that shrank below the remembered height leaves the drawer taller
  // than its own ceiling. Re-clamping on resize is what keeps a drawer opened
  // on a large monitor from swallowing a small one.
  useEffect(() => {
    const onResize = () => {
      setViewport(viewportHeight());
      setHeight((current) => clampDrawerHeight(current, viewportHeight()));
    };
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);

  const startResize = useCallback(
    (event: React.PointerEvent) => {
      drag.current = { startY: event.clientY, startHeight: height };
      // From here the reader's height, not a default.
      setHeight(height);
      setDragged(true);
      setResizing(true);
      // Pointer capture, so the drag survives the cursor leaving a 5px grip —
      // which it does immediately, since the grip is what the drag is moving.
      // Captured events retarget to this element, so the listeners go here
      // rather than on the window.
      const target = event.currentTarget as HTMLElement;
      target.setPointerCapture(event.pointerId);

      const onMove = (move: PointerEvent) => {
        const origin = drag.current;
        if (!origin) return;
        setHeight(
          clampDrawerHeight(
            heightFromDrag(origin.startHeight, origin.startY, move.clientY),
            viewportHeight(),
          ),
        );
      };
      const onUp = () => {
        drag.current = null;
        setResizing(false);
        target.removeEventListener('pointermove', onMove);
        target.removeEventListener('pointerup', onUp);
        // Persist once, on release — not per move. A drag crosses a hundred
        // heights and the user chose exactly one of them.
        writeDrawerHeight(latestHeight.current);
      };
      target.addEventListener('pointermove', onMove);
      target.addEventListener('pointerup', onUp);
    },
    [height],
  );

  // Reads `mode` from the closure rather than from a `setMode` updater: the
  // caller needs the answer *now* — the editor's escape chain uses it to decide
  // whether to fall through to the next handler — and an updater's return value
  // is not available synchronously.
  const collapseOverlay = useCallback(() => {
    if (mode !== 'expanded') return false;
    setMode('docked');
    return true;
  }, [mode]);

  /**
   * Back to the opening height, docked (E6) — what a double-click on the grip
   * does, and what **Reset layout** does to this dock.
   *
   * It forgets the remembered height rather than writing the default over it:
   * "I have never dragged this" and "I dragged it to exactly 270" are different
   * states, and only the first one is what a reset leaves behind.
   */
  const resetLayout = useCallback(() => {
    clearDrawerHeight();
    setDragged(false);
    setHeight(defaultDrawerHeight(viewportHeight()));
    // Collapsed is a choice about this run, not a layout; expanded is a mode
    // you are in. Both give way, because a reset that left the drawer over the
    // whole editor would not look like one.
    setMode('docked');
  }, []);

  useLayoutReset(resetLayout);

  return {
    mode,
    height,
    setMode,
    toggleExpand: useCallback(() => setMode(toggleExpanded), []),
    collapseOverlay,
    resetLayout,
    startResize,
    resizing,
  };
}
