/**
 * The connection between two steps.
 *
 * Until now edges were React Flow's default: a bezier hairline in
 * `--hairline-2`, no arrowhead, no label, and no idea a run was happening.
 * Three things change.
 *
 * 1. **Orthogonal routing.** `getSmoothStepPath` instead of a bezier. A
 *    workflow is a diagram, not a graph of continuous functions — right angles
 *    read as "this then that", and parallel runs stay parallel instead of
 *    bowing into each other.
 * 2. **A direction and a name.** An arrowhead, because which way data moves is
 *    the first thing anyone asks; and the source port's name on the edge when
 *    it isn't the default `main`, so an If's two branches say `true` and
 *    `false` on the canvas rather than only in the inspector.
 * 3. **Run state.** A traversed edge darkens to `--edge-done`; the edge feeding
 *    the step that is running right now carries a dash-flow animation. That is
 *    the whole "watch it run" story — you follow the moving line.
 *
 * State comes in through `data` (set in `FlowCanvas` from `RunProgress`), never
 * derived here: one place decides what a run means, and both the edges and the
 * tiles read it.
 *
 * 4. **A place to put the next step.** Hovering a data connection thickens it
 *    and offers a "+" at its midpoint; clicking it opens the step picker in
 *    insert mode. This is the reason edges became a component at all rather
 *    than a `defaultEdgeOptions` style. The decision about *which* edges can
 *    host one, and what the click then does to the graph, is in
 *    `edge-insert.ts` — this file only draws it.
 */

import { useState } from 'react';
import { BaseEdge, EdgeLabelRenderer, getSmoothStepPath, type EdgeProps } from '@xyflow/react';

import { cn } from '../lib/utils';
import { useEdgeInsert } from './edge-insert';

/** How a run has touched this edge. */
export type EdgeRunState =
  | 'idle'
  /** Data has passed along it — the source finished and the target started. */
  | 'done'
  /** It feeds the step running right now. */
  | 'flowing'
  /** The run went elsewhere; dimmed so the path taken stands out. */
  | 'untaken';

export interface DataEdgeData {
  runState?: EdgeRunState;
  /** The source port's name, when it isn't `main`. Rendered as a chip. */
  portLabel?: string;
  /** A step may be spliced into this connection (`isInsertableEdge`, plus the
   *  canvas being editable at all). Decided in `FlowCanvas`, never here. */
  insertable?: boolean;
  /** This edge was just drawn by a splice — reveal it rather than blinking it
   *  into place. Set by `spliceEdges`; the animation runs once. */
  entering?: boolean;
  [key: string]: unknown;
}

/** Stroke, weight and marker per state. Weights come from `--edge-w*`; the
 *  arrowheads are deliberately light (an earlier pass at ~2.1–2.6 read as
 *  barbs and dominated the line they were meant to terminate). */
const STROKE: Record<EdgeRunState, { color: string; width: string; marker: number }> = {
  idle: { color: 'var(--edge)', width: 'var(--edge-w)', marker: 1.5 },
  done: { color: 'var(--edge-done)', width: 'var(--edge-w-done)', marker: 1.6 },
  flowing: { color: 'var(--brand)', width: 'var(--edge-w-hot)', marker: 1.9 },
  untaken: { color: 'var(--edge)', width: 'var(--edge-w)', marker: 1.5 },
};

/** The hit area for hovering a connection. React Flow's default is 20; a
 *  connection is a 2px line that people aim at with a mouse, and 20 is a near
 *  miss often enough to feel broken. 24 is forgiving without two parallel
 *  edges one slot apart fighting over the pointer. */
const INTERACTION_WIDTH = 24;

export function DataEdge({
  id,
  source,
  target,
  sourceHandleId,
  targetHandleId,
  sourceX,
  sourceY,
  targetX,
  targetY,
  sourcePosition,
  targetPosition,
  data,
  selected,
  style,
  // `markerEnd` from `defaultEdgeOptions` is deliberately not accepted: this
  // edge draws its own, coloured to match whatever run state it is in.
}: EdgeProps) {
  /* Two flags, not one. The "+" sits in the label layer, which is *above* the
     edge svg, so moving the pointer from the line onto the pill fires the
     line's mouseleave — one shared flag would drop to false and the pill would
     vanish under the cursor that was reaching for it. Each surface owns its
     own, and the affordance is up while either is true. */
  const [overPath, setOverPath] = useState(false);
  const [overPill, setOverPill] = useState(false);
  const requestInsert = useEdgeInsert();
  const [path, labelX, labelY] = getSmoothStepPath({
    sourceX,
    sourceY,
    sourcePosition,
    targetX,
    targetY,
    targetPosition,
    // Tighter than React Flow's default 5: at the tile's 18px corner radius a
    // large edge radius made short hops look like they were dodging something.
    borderRadius: 8,
  });

  const edgeData = data as DataEdgeData | undefined;
  const state = edgeData?.runState ?? 'idle';
  const portLabel = edgeData?.portLabel;
  const insertable = Boolean(edgeData?.insertable) && requestInsert !== null;
  const entering = Boolean(edgeData?.entering) && state !== 'flowing';
  /* "Hot" = the pointer is on this connection and something can be done with
     it. It is the same weight the live-run edge uses, on purpose: both mean
     "this line is the one that matters right now". */
  const hot = insertable && (overPath || overPill);
  const tone = STROKE[state];
  const color = selected || hot ? 'var(--brand)' : tone.color;
  const width = hot ? 'var(--edge-w-hot)' : tone.width;
  // One marker per edge rather than three shared defs: a shared `<defs>` would
  // have to live in React Flow's own edge `<svg>`, which it does not expose.
  const markerId = `tamtree-arrow-${id}`;

  return (
    <g
      /* On the group, not the visible path: the hover has to be armed by the
         fat invisible interaction path `BaseEdge` draws beside it, which is
         the whole reason a 2px line is hoverable at all. */
      onMouseEnter={() => setOverPath(true)}
      onMouseLeave={() => setOverPath(false)}
    >
      <defs>
        <marker
          id={markerId}
          viewBox="0 0 10 10"
          refX="8"
          refY="5"
          markerWidth="6"
          markerHeight="6"
          orient="auto-start-reverse"
        >
          <path
            d="M 1 1 L 8.5 5 L 1 9"
            fill="none"
            stroke={color}
            strokeWidth={tone.marker}
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </marker>
      </defs>
      <BaseEdge
        id={id}
        path={path}
        markerEnd={`url(#${markerId})`}
        interactionWidth={INTERACTION_WIDTH}
        /* `pathLength` normalises the dash reveal: without it the dash array
           would have to know how long this particular path is. Only set while
           revealing — it would also rescale the run's dash-flow pattern. */
        {...(entering ? { pathLength: 1 } : {})}
        className={cn(
          state === 'flowing' && 'tamtree-edge-flowing',
          entering && 'tamtree-edge-entering',
        )}
        style={{
          ...style,
          stroke: color,
          strokeWidth: width,
          strokeLinecap: 'round',
          opacity: state === 'untaken' ? 0.4 : 1,
          transition:
            'stroke var(--motion-duration-micro) var(--motion-easing-standard),' +
            'stroke-width var(--motion-duration-micro) var(--motion-easing-standard),' +
            'opacity var(--motion-duration-short) var(--motion-easing-standard)',
        }}
      />
      {(portLabel || insertable) && (
        <EdgeLabelRenderer>
          {/* One anchor at the path midpoint holding both; the chip names the
              port at rest, the "+" replaces it on hover. Stacking them beats
              offsetting one, which would put the affordance somewhere
              different depending on whether the edge happened to be labelled. */}
          <div
            className="nodrag nopan pointer-events-none absolute"
            style={{ transform: `translate(-50%, -50%) translate(${labelX}px, ${labelY}px)` }}
          >
            {portLabel && (
              <span
                className={cn(
                  'block rounded-full border border-hairline-2 bg-surface px-2 py-[2px] text-[10.5px] font-[650] tracking-[0.01em] text-ink-2 shadow-card',
                  'transition-opacity duration-micro ease-standard',
                  hot && 'opacity-0',
                )}
              >
                {portLabel}
              </span>
            )}
            {insertable && (
              <button
                type="button"
                aria-label={`Insert a step between ${source} and ${target}`}
                title="Insert a step here"
                onMouseEnter={() => setOverPill(true)}
                onMouseLeave={() => setOverPill(false)}
                onClick={(event) => {
                  event.stopPropagation();
                  requestInsert?.({
                    edgeId: id,
                    source,
                    sourcePort: portName(sourceHandleId, 'out-'),
                    target,
                    targetPort: portName(targetHandleId, 'in-'),
                  });
                }}
                className={cn(
                  'absolute left-1/2 top-1/2 flex size-6 -translate-x-1/2 -translate-y-1/2 items-center justify-center',
                  'rounded-full border-2 border-page bg-brand text-[15px] font-semibold leading-none text-white shadow-card',
                  'transition-[opacity,transform] duration-micro ease-enter',
                  /* Invisible *and* inert at rest: a 24px live target at every
                     edge midpoint would eat blank-canvas clicks (which is how
                     the inspector's empty state is reached). */
                  hot
                    ? 'pointer-events-auto scale-100 opacity-100'
                    : 'pointer-events-none scale-50 opacity-0',
                )}
              >
                <span aria-hidden className="-mt-px">
                  +
                </span>
              </button>
            )}
          </div>
        </EdgeLabelRenderer>
      )}
    </g>
  );
}

/** `out-main` → `main`. React Flow reports the handle id; the graph speaks in
 *  port names. Mirrors `handlePort` in `convert.ts`. */
function portName(handle: string | null | undefined, prefix: string): string {
  if (!handle) return 'main';
  return handle.startsWith(prefix) ? handle.slice(prefix.length) : handle;
}

export const EDGE_TYPES = { data: DataEdge };
