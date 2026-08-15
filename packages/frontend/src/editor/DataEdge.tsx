/**
 * The connection between two steps.
 *
 * Until now edges were React Flow's default: a bezier hairline in
 * `--line-2`, no arrowhead, no label, and no idea a run was happening.
 * Four things change.
 *
 * 1. **Bezier routing, no arrowhead.** W2.5 reverses an earlier decision
 *    (`getSmoothStepPath`, right-angle routing, a direction-carrying
 *    arrowhead — see git history if you need the old reasoning). "Workflow
 *    Canvas 03" draws every connection as a smooth curve with no arrowhead at
 *    all, and taken as a whole the canvas reads *better* for it at the 60px
 *    tile size: a diagram of small round tiles connected by right angles
 *    looked like a circuit board, and the arrowhead — sized for a 72px card —
 *    had nothing left to sit against. Direction is still legible without one:
 *    ports enter left/leave right (or bottom/top for `ai_*`), which already
 *    says which way data moves. `getBezierPath` replaces `getSmoothStepPath`;
 *    nothing else about *why* an edge exists (state, insert, label) changed.
 * 2. **A name.** The source port's name renders on the edge when it isn't the
 *    default `main`, so an If's two branches say `true` and `false` on the
 *    canvas rather than only in the inspector.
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
 *
 * Colour note (superseded 2026-08-15, W2.6): W2.5 kept `--edge` at its
 * audited value because the mock's own idle grey clears only ≈1.5:1 against
 * the canvas backdrop, under the 3:1 `tokens.css` verified for it. The user
 * has since chosen mock fidelity for that colour anyway, deliberately, after
 * being shown the tradeoff — see `tokens.css`'s edge colour note for the
 * before/after values. `--edge-done` is untouched; only the idle edge moved.
 */

import { useState } from 'react';
import { BaseEdge, EdgeLabelRenderer, getBezierPath, type EdgeProps } from '@xyflow/react';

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

/** Stroke and weight per state, from `--edge-w*`. W2.5 drops the third
 *  (`marker`) column that used to size the arrowhead — there is no arrowhead
 *  any more (see the header). */
const STROKE: Record<EdgeRunState, { color: string; width: string }> = {
  idle: { color: 'var(--edge)', width: 'var(--edge-w)' },
  done: { color: 'var(--edge-done)', width: 'var(--edge-w-done)' },
  flowing: { color: 'var(--brand)', width: 'var(--edge-w-hot)' },
  untaken: { color: 'var(--edge)', width: 'var(--edge-w)' },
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
}: EdgeProps) {
  /* Two flags, not one. The "+" sits in the label layer, which is *above* the
     edge svg, so moving the pointer from the line onto the pill fires the
     line's mouseleave — one shared flag would drop to false and the pill would
     vanish under the cursor that was reaching for it. Each surface owns its
     own, and the affordance is up while either is true. */
  const [overPath, setOverPath] = useState(false);
  const [overPill, setOverPill] = useState(false);
  const requestInsert = useEdgeInsert();
  // W2.5: bezier, not orthogonal — see the header. `getBezierPath` derives its
  // own control-point offset from the distance between the two ports, the
  // same "half the gap, with a floor" shape the mock's own path formula uses.
  const [path, labelX, labelY] = getBezierPath({
    sourceX,
    sourceY,
    sourcePosition,
    targetX,
    targetY,
    targetPosition,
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

  return (
    <g
      /* On the group, not the visible path: the hover has to be armed by the
         fat invisible interaction path `BaseEdge` draws beside it, which is
         the whole reason a 2px line is hoverable at all. */
      onMouseEnter={() => setOverPath(true)}
      onMouseLeave={() => setOverPath(false)}
    >
      <BaseEdge
        id={id}
        path={path}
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
                  /* W2.5: the mock's chip geometry — radius 8 (not a pill),
                     9px/2px padding, 11px/600 text, a soft drop shadow. The
                     colour stays `--line-2`/`--ink-2`: the mock's own chip
                     colours are a near-duplicate grey this app already has an
                     audited token for, and its active/warm variant is the
                     *edge*'s job (brand-coloured when `flowing`), not the
                     chip's — see the W5 sweep note in the subproject plan. */
                  'block rounded-btn border border-line-2 bg-surface px-[9px] py-[2px] text-xs font-semibold tracking-[0.01em] text-ink-2',
                  'shadow-[0_2px_6px_-3px_rgba(17,24,39,.2)]',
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
                  /* W2.5: 28px (was 24), white with an accent-tinted outline
                     and glyph (was a filled brand circle) — the mock's own
                     insert button. `tamtree-insert-pop` plays once each time
                     the button turns hot, mirroring the mock's `wfpop`
                     overshoot. */
                  'absolute left-1/2 top-1/2 flex size-7 -translate-x-1/2 -translate-y-1/2 items-center justify-center',
                  'rounded-full border-[1.5px] border-[color-mix(in_srgb,var(--brand)_25%,transparent)]',
                  'bg-surface text-lg font-semibold leading-none text-brand',
                  'shadow-[0_6px_16px_-6px_rgba(var(--brand-rgb),.5)]',
                  'transition-[opacity,transform] duration-micro ease-enter',
                  /* Invisible *and* inert at rest: a 28px live target at every
                     edge midpoint would eat blank-canvas clicks (which is how
                     the inspector's empty state is reached). W2.6: gains the
                     mock's continuous pulse ring while hot, alongside the
                     one-shot entrance — `tamtree-insert-pop` plays once and
                     finishes, `tamtree-insert-hot-ring` keeps going for as
                     long as the button stays hot. */
                  hot
                    ? 'pointer-events-auto scale-100 opacity-100 tamtree-insert-pop tamtree-insert-hot-ring'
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
