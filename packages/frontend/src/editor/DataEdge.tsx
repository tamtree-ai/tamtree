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
 * PR 7's hover-insert affordance will live in this component too — it is the
 * reason edges became a component at all rather than a `defaultEdgeOptions`
 * style.
 */

import { BaseEdge, EdgeLabelRenderer, getSmoothStepPath, type EdgeProps } from '@xyflow/react';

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

export function DataEdge({
  id,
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

  const state = (data as DataEdgeData | undefined)?.runState ?? 'idle';
  const portLabel = (data as DataEdgeData | undefined)?.portLabel;
  const tone = STROKE[state];
  const color = selected ? 'var(--brand)' : tone.color;
  // One marker per edge rather than three shared defs: a shared `<defs>` would
  // have to live in React Flow's own edge `<svg>`, which it does not expose.
  const markerId = `tamtree-arrow-${id}`;

  return (
    <>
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
        className={state === 'flowing' ? 'tamtree-edge-flowing' : undefined}
        style={{
          ...style,
          stroke: color,
          strokeWidth: tone.width,
          strokeLinecap: 'round',
          opacity: state === 'untaken' ? 0.4 : 1,
          transition:
            'stroke var(--motion-duration-micro) var(--motion-easing-standard),' +
            'stroke-width var(--motion-duration-micro) var(--motion-easing-standard),' +
            'opacity var(--motion-duration-short) var(--motion-easing-standard)',
        }}
      />
      {portLabel && (
        <EdgeLabelRenderer>
          <span
            className="nodrag nopan pointer-events-none absolute rounded-full border border-hairline-2 bg-surface px-2 py-[2px] text-[10.5px] font-[650] tracking-[0.01em] text-ink-2 shadow-card"
            style={{ transform: `translate(-50%, -50%) translate(${labelX}px, ${labelY}px)` }}
          >
            {portLabel}
          </span>
        </EdgeLabelRenderer>
      )}
    </>
  );
}

export const EDGE_TYPES = { data: DataEdge };
