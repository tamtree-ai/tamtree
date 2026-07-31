/**
 * Shared z-order for `Modal`/`SlidePanel` (task 2.4) — needed once a
 * create-in-place drawer can open *over* an already-open picker dialog.
 * Both primitives render un-portaled, at a fixed `z-50`, each with its own
 * `window` Escape listener; stacked with no coordination, a single Escape
 * press would fire both listeners and close both dialogs at once, and DOM
 * order (not z-index) would decide which one visually painted on top —
 * fragile if the two are ever siblings in a different order.
 *
 * `useDialogStack` gives each currently-open dialog an increasing depth
 * (0 = base layer) to use as its own z-index offset, and only calls `onClose`
 * for the topmost one on Escape.
 */

import { useEffect, useRef, useState } from 'react';

let nextId = 0;
let stack: number[] = [];

export function useDialogStack(isOpen: boolean, onClose: () => void): number {
  const idRef = useRef<number | null>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;
  const [depth, setDepth] = useState(0);

  useEffect(() => {
    if (!isOpen) return;
    const id = nextId++;
    idRef.current = id;
    stack.push(id);
    setDepth(stack.length - 1);
    return () => {
      stack = stack.filter((entry) => entry !== id);
      idRef.current = null;
    };
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return;
      if (stack.length > 0 && stack[stack.length - 1] === idRef.current) onCloseRef.current();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isOpen]);

  return depth;
}

/** Test-only reset — the module-level stack otherwise leaks between tests. */
export function __resetDialogStackForTests() {
  nextId = 0;
  stack = [];
}
