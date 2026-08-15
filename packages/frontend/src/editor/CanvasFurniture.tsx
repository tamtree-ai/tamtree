/**
 * Canvas furniture — the minimap and viewport controls, bottom-right.
 *
 * Replaces React Flow's stock `<Controls>`, which sat bottom-left and offered
 * zoom in/out/fit/lock as four identical icon buttons with no readout. Three
 * things change, all of them things a workflow canvas is judged on:
 *
 * 1. **A minimap.** Auto-layout runs graphs off-screen fast, and until now the
 *    only way to know a step existed was to hunt for it. Nodes are painted in
 *    their category colour (`tileFor`), so the minimap is a legible thumbnail
 *    of the same picture the canvas shows rather than a grey smear.
 * 2. **A zoom readout that is also a control.** The percentage is a button that
 *    resets to 100% — the single most common thing anyone wants after pinching
 *    a trackpad, and previously unreachable without repeated clicking.
 * 3. **Focus-on-selected.** Fit frames the whole graph; focus frames the step
 *    you are actually working on, which is what you want on anything past a
 *    dozen nodes. Disabled, with a reason, when nothing is selected.
 *
 * It lives in its own file rather than inside `FlowCanvas` because it is
 * self-contained, has real behaviour worth testing on its own, and `FlowCanvas`
 * is already ~1400 lines.
 */

import { MiniMap, useReactFlow, useStore } from '@xyflow/react';
import { Crosshair, Maximize } from 'lucide-react';
import { useCallback } from 'react';

import { cn } from '../lib/utils';
import type { CanvasNode } from './convert';
import { FLOAT_BOTTOM_CLASS, FLOAT_INSET_PX } from './inspector-layout';
import { tileFor } from './tiles';

/** Breathing room left above the graph when fitting or focusing, so a framed
 *  node never sits flush under the canvas's top chrome. A fixed pad, not
 *  measured insets: everything above the canvas is real layout, so the
 *  viewport's own height already excludes it. */
export const CANVAS_TOP_PAD = 20;

/** How close `fitView` gets. Matches the existing mount-time `fitView`
 *  (`maxZoom: 1`) so the button and the initial framing agree. */
const FIT_OPTIONS = { maxZoom: 1, padding: 0.18 } as const;

/** Framing *one* step: the Focus button's behaviour, exported because it is no
 *  longer only a button. Three callers now put a single step in the middle of
 *  the canvas — this control, ⌘K's "go to step", and the automatic framing when
 *  a selection opens the step panel and the workflow stops fitting beside it —
 *  and a canvas where "focus" means three slightly different framings is a
 *  canvas that feels arbitrary. The zoom cap keeps a one-step jump from filling
 *  the screen with a 72px tile; the padding leaves the neighbours visible,
 *  because "where is this step" is usually really "what is around it". */
export const FOCUS_VIEW_OPTIONS = { maxZoom: 1.2, padding: 0.4, duration: 200 } as const;

/** Minimap box. The 4:3-ish ratio is close enough to a typical canvas column
 *  that the graph doesn't sit in a letterboxed strip. */
const MINIMAP_W = 148;
const MINIMAP_H = 108;

const BUTTON_CLASS =
  'flex h-7 items-center justify-center rounded px-2 text-sm font-medium text-ink-2 ' +
  'transition-colors duration-micro ease-standard hover:bg-surface-2 hover:text-ink ' +
  'disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent';

export interface CanvasFurnitureProps {
  /** The selected node's id, or null. Drives Focus. */
  selectedId: string | null;
  /** How far the step panel reaches in from the right, as a CSS length — the
   *  furniture sits in the bottom-right corner of a canvas the panel now floats
   *  over, so without this the minimap and the zoom bar spend their whole lives
   *  underneath it. A length rather than a number so it can be
   *  `var(--inspector-w)`, which is `vw`-based: the offset then re-resolves on
   *  a window resize the same way the panel's own width does. */
  rightInset?: string;
  /** Hide the minimap. Always on today: an auto-hide threshold ("appears once
   *  you pass four steps") was tried and dropped — furniture that moves in and
   *  out of existence reads as instability, and nobody discovers a rule they
   *  never see fire. The prop exists for PR 8's explicit ⌘K toggle, which is a
   *  choice the user makes and therefore one they can remember. */
  showMiniMap?: boolean;
}

export function CanvasFurniture({
  selectedId,
  showMiniMap = true,
  rightInset = `${FLOAT_INSET_PX}px`,
}: CanvasFurnitureProps) {
  const { zoomIn, zoomOut, zoomTo, fitView } = useReactFlow();
  // Subscribe to the transform rather than polling `getZoom()` — the readout
  // has to re-render on every wheel tick, and `getZoom()` in a render body
  // would read a stale value on the first frame after a pinch.
  const zoom = useStore((state) => state.transform[2]);

  const onFit = useCallback(() => {
    void fitView({ ...FIT_OPTIONS, duration: 200 });
  }, [fitView]);

  const onFocus = useCallback(() => {
    if (!selectedId) return;
    void fitView({ nodes: [{ id: selectedId }], ...FOCUS_VIEW_OPTIONS });
  }, [fitView, selectedId]);

  return (
    <div
      /* `right` is inline because it is computed; the transition matches the
         panel's drawer, so the corner travels with it rather than jumping to
         its new home while the panel is still sliding in. */
      className={cn(
        'pointer-events-none absolute z-10 flex flex-col items-end gap-2',
        'transition-[right] duration-short ease-standard',
        FLOAT_BOTTOM_CLASS,
      )}
      style={{ right: rightInset }}
    >
      {showMiniMap && (
        <MiniMap
          /* Size goes through `style`, not Tailwind. React Flow reads
             `style.width`/`style.height` to compute the svg's viewBox — a
             `!w-[…]` class resizes the box but leaves the viewBox on the 200×150
             default, and the graph renders clipped and off-centre inside it.
             (Seen in the browser, not in jsdom, which computes no styles.) */
          style={{ width: MINIMAP_W, height: MINIMAP_H }}
          /* React Flow places the minimap absolutely; this one is stacked by
             the flex column above the button bar, so that is neutralised. */
          className="pointer-events-auto !relative !bottom-auto !right-auto !m-0 overflow-hidden rounded-md border border-line-2 !bg-surface"
          pannable
          zoomable
          ariaLabel="Workflow minimap"
          nodeBorderRadius={3}
          nodeColor={miniMapNodeColor}
          nodeStrokeColor={miniMapNodeStroke}
          nodeStrokeWidth={2}
          maskColor="var(--brand-soft)"
        />
      )}
      <div className="pointer-events-auto flex items-center gap-0.5 rounded-md border border-line-2 bg-surface/95 p-1 backdrop-blur">
        <button type="button" aria-label="Zoom out" title="Zoom out" className={BUTTON_CLASS} onClick={() => zoomOut()}>
          −
        </button>
        <button
          type="button"
          title="Reset zoom to 100%"
          className={`${BUTTON_CLASS} min-w-11 tabular-nums`}
          onClick={() => zoomTo(1, { duration: 160 })}
        >
          {Math.round(zoom * 100)}%
        </button>
        <button type="button" aria-label="Zoom in" title="Zoom in" className={BUTTON_CLASS} onClick={() => zoomIn()}>
          +
        </button>
        <span aria-hidden className="mx-0.5 h-4 w-px bg-line-2" />
        <button
          type="button"
          aria-label="Fit"
          title="Fit the whole workflow in view"
          className={BUTTON_CLASS}
          onClick={onFit}
        >
          <Maximize className="h-4 w-4" aria-hidden />
        </button>
        <button
          type="button"
          aria-label="Focus"
          title={selectedId ? 'Centre the selected step' : 'Select a step to focus it'}
          disabled={!selectedId}
          className={BUTTON_CLASS}
          onClick={onFocus}
        >
          <Crosshair className="h-4 w-4" aria-hidden />
        </button>
      </div>
    </div>
  );
}

/** Category wash for the minimap body. Member nodes (crew) carry no manifest,
 *  and neither does a node whose type isn't registered — both fall through to
 *  the neutral wash rather than disappearing. */
function miniMapNodeColor(node: { data?: unknown }): string {
  const manifest = (node.data as CanvasNode['data'] | undefined)?.manifest;
  return manifest ? tileFor(manifest).soft : 'var(--neutral-soft)';
}

/** Category ink as the outline — at minimap scale a 148px-wide thumbnail is
 *  mostly outline, so the stroke is what actually carries the colour. */
function miniMapNodeStroke(node: { data?: unknown }): string {
  const manifest = (node.data as CanvasNode['data'] | undefined)?.manifest;
  return manifest ? tileFor(manifest).ink : 'var(--ink-3)';
}
