/**
 * F1 — canvas controls that stay tappable however far the canvas is zoomed out.
 *
 * Everything on the canvas lives inside React Flow's zoom transform, so a
 * control declared at 44px paints at `44 × zoom` on screen. `fitView` lands on
 * ~0.65 in iPad portrait, where the phase-2 expand pill measured **28.9px** —
 * well under the 44px floor phase 1 set, and measured rather than estimated:
 * it is what made the portrait case of `workflow-v3-phase2.spec.ts` fail before
 * the assertion was weakened to read the control's own CSS height.
 *
 * The fix is to counter-scale the *control*, not the tile: the tile is the
 * shape of the workflow and is supposed to shrink. The exposed band is zoom
 * 0.6 → 1.0 (below 0.6 the labels and pills hide entirely), which is most of
 * the time on a tablet, because that is exactly where `fitView` puts a flow of
 * any size.
 *
 * **Coarse pointers only.** On a mouse the current sizes are correct and
 * counter-scaling would make controls balloon as you zoom out. The gate is the
 * `canvas-counter` utility's own `pointer: coarse` media query; this module
 * only supplies the number, because the value is dynamic and Tailwind cannot
 * template it into a class (the same constraint `tiles.ts` documents for its
 * colour pairs).
 */

import { useStore } from '@xyflow/react';

/** Past this the control would grow without bound as the canvas zooms out —
 *  2.2 is zoom ≈ 0.45, below which the tile is a chip and its controls are
 *  hidden anyway. */
export const MAX_COUNTER_SCALE = 2.2;

/** How much to grow a canvas control so it lands at its declared size on
 *  screen. Never shrinks anything: above zoom 1 a control is already over the
 *  floor, and growing it there would make a zoomed-in canvas look broken. */
export function counterScale(zoom: number): number {
  if (!Number.isFinite(zoom) || zoom >= 1) return 1;
  if (zoom <= 0) return MAX_COUNTER_SCALE;
  return Math.min(1 / zoom, MAX_COUNTER_SCALE);
}

/** The live counter-scale for the canvas this component is rendered inside.
 *  One hook so `TamtreeNode` and `SubflowGroupNode` cannot drift apart. */
export function useCanvasCounterScale(): number {
  return useStore((state) => counterScale(state.transform[2]));
}

/** The inline style a counter-scaled control carries. Paired with the
 *  `canvas-counter` utility, which applies it only on a coarse pointer.
 *
 *  `transformOrigin` matters: a control anchored to a tile's right edge must
 *  grow away from the tile, not over it. */
export function counterScaleStyle(
  scale: number,
  origin: 'center' | 'left center' | 'right center' | 'top center' = 'center',
): React.CSSProperties {
  return {
    ['--canvas-counter' as string]: String(scale),
    ['--canvas-counter-origin' as string]: origin,
  };
}
