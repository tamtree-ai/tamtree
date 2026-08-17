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
 *
 * **E3/E4 add a second cluster, and it only exists while a run does.** Follow
 * run, Jump to failure and the legend are answers to questions you can only
 * ask about a run, so on a canvas that has never been run they would be three
 * controls that do nothing. A legend in particular is chrome when it is
 * permanent and help when it arrives with the colours it explains.
 */

import { MiniMap, useReactFlow, useStore } from '@xyflow/react';
import { Crosshair, Flag, LocateFixed, Maximize } from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef } from 'react';

import { cn } from '../lib/utils';
import type { CanvasNode } from './convert';
import { FLOAT_BOTTOM_CLASS, FLOAT_INSET_PX } from './inspector-layout';
import type { TileRunState } from './run-graph';
import { KIND_TILE, tileFor } from './tiles';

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
  /** E3/E4: a run is on screen — the live one, or the flow's last. What puts
   *  the run cluster and the legend there, and what switches the minimap from
   *  category colours to run colours. */
  hasRun?: boolean;
  /** E3: the step executing right now, or null. What Follow run follows. */
  runningId?: string | null;
  /** E3: whether Follow run is on. Owned by `FlowCanvas` rather than here
   *  because switching it *off* is the important half and only the canvas
   *  hears a user pan (React Flow's `onMoveStart`) — see `onFollowRunChange`. */
  followRun?: boolean;
  onFollowRunChange?: (follow: boolean) => void;
  /** E3: select the step this run failed at. Absent when the run did not fail,
   *  which is also when the button is not drawn. */
  onJumpToFailure?: (() => void) | null;
}

export function CanvasFurniture({
  selectedId,
  showMiniMap = true,
  rightInset = `${FLOAT_INSET_PX}px`,
  hasRun = false,
  runningId = null,
  followRun = false,
  onFollowRunChange,
  onJumpToFailure,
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

  /* E3 — Follow run. The frame moves once per step, when the step *changes*,
     which is what `framed` is for: without it every unrelated re-render during
     a long step would re-issue the same `fitView` and the canvas would twitch
     under a cursor that is trying to read it.

     It is deliberately the same `FOCUS_VIEW_OPTIONS` the Focus button and ⌘K
     use. "Follow the run" and "show me this step" are the same request made
     twice, and a canvas that frames a step three slightly different ways
     depending on who asked feels arbitrary.

     Switching follow off clears `framed` so switching it back on re-frames the
     step running now — the click means "catch me up", and doing nothing until
     the *next* step would look like the toggle had not worked. */
  const framed = useRef<string | null>(null);
  useEffect(() => {
    if (!followRun || !runningId) {
      framed.current = null;
      return;
    }
    if (framed.current === runningId) return;
    framed.current = runningId;
    void fitView({ nodes: [{ id: runningId }], ...FOCUS_VIEW_OPTIONS });
  }, [followRun, runningId, fitView]);

  /* E4: the minimap's colours depend on whether a run is on screen, so the two
     painters are built per `hasRun` rather than being module constants. Memoised
     because React Flow re-renders the minimap when they change identity, and a
     new pair of functions on every parent render would repaint every node. */
  const nodeColor = useMemo(() => (hasRun ? runMiniMapColor : miniMapNodeColor), [hasRun]);
  const nodeStroke = useMemo(() => (hasRun ? runMiniMapStroke : miniMapNodeStroke), [hasRun]);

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
      {hasRun && <RunLegend />}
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
          nodeColor={nodeColor}
          nodeStrokeColor={nodeStroke}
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
        {/* E3: the run controls join the same bar rather than opening a second
            one — they are viewport controls too, and a canvas that grows a new
            floating cluster the first time you press Run has moved its
            furniture on you at the worst moment. */}
        {hasRun && (
          <>
            <span aria-hidden className="mx-0.5 h-4 w-px bg-line-2" />
            <button
              type="button"
              aria-label="Follow run"
              aria-pressed={followRun}
              title={
                followRun
                  ? 'Following the run — panning the canvas turns this off'
                  : 'Keep the running step in view'
              }
              className={cn(BUTTON_CLASS, followRun && 'bg-running-soft text-running-ink')}
              onClick={() => onFollowRunChange?.(!followRun)}
            >
              <LocateFixed className="h-4 w-4" aria-hidden />
            </button>
            {onJumpToFailure && (
              <button
                type="button"
                aria-label="Jump to failure"
                title="Select the step this run failed at"
                className={cn(BUTTON_CLASS, 'text-danger-ink hover:bg-danger-soft')}
                onClick={onJumpToFailure}
              >
                <Flag className="h-4 w-4" aria-hidden />
              </button>
            )}
          </>
        )}
      </div>
    </div>
  );
}

/** Category wash for the minimap body — the tile's own, so a thumbnail dot is
 *  the colour of the tile it stands for. Member nodes (crew) carry no manifest,
 *  and neither does a node whose type isn't registered; both fall through to the
 *  `ai_sub` tile rather than to a hand-written token, which is what keeps the
 *  fallback inside the same system as everything else here. */
function miniMapNodeColor(node: { data?: unknown }): string {
  const manifest = (node.data as CanvasNode['data'] | undefined)?.manifest;
  return manifest ? tileFor(manifest).soft : KIND_TILE.ai_sub.soft;
}

/** Category ink as the outline — at minimap scale a 148px-wide thumbnail is
 *  mostly outline, so the stroke is what actually carries the colour. */
function miniMapNodeStroke(node: { data?: unknown }): string {
  const manifest = (node.data as CanvasNode['data'] | undefined)?.manifest;
  return manifest ? tileFor(manifest).ink : KIND_TILE.ai_sub.ink;
}

/**
 * E4 — the same tiles, painted by what the run did to them.
 *
 * The category colours answer "what kind of step is that", which is a question
 * you ask while building. During and after a run the question changes to "where
 * did it get to, and where did it stop", and on a graph too large to fit the
 * minimap is the only place either is answerable at a glance — the canvas
 * itself is showing you six of forty nodes.
 *
 * `queued` and `idle` stay neutral rather than taking a colour: at 148px a
 * fifth hue is noise, and "nothing has happened here" is exactly what an
 * uncoloured mark says. `skipped` fades instead of colouring, the same move the
 * tile makes (`STATE_CLASS`), because a branch not taken must recede rather
 * than compete with the one that was.
 */
const RUN_MINIMAP: Record<TileRunState, { fill: string; stroke: string }> = {
  running: { fill: 'var(--running-soft)', stroke: 'var(--running)' },
  succeeded: { fill: 'var(--good-soft)', stroke: 'var(--good)' },
  failed: { fill: 'var(--danger-soft)', stroke: 'var(--danger)' },
  skipped: {
    fill: 'color-mix(in srgb, var(--ink-3) 12%, transparent)',
    stroke: 'color-mix(in srgb, var(--ink-3) 40%, transparent)',
  },
  queued: { fill: 'var(--neutral-soft)', stroke: 'var(--line-2)' },
  idle: { fill: 'var(--neutral-soft)', stroke: 'var(--line-2)' },
};

/** The run state a minimap node draws in. Nodes with no `runState` at all —
 *  crew members, a node added since the run — read as `idle`, which is the
 *  honest answer: this run has nothing to say about them. */
function runStateOf(node: { data?: unknown }): TileRunState {
  return (node.data as CanvasNode['data'] | undefined)?.runState ?? 'idle';
}

function runMiniMapColor(node: { data?: unknown }): string {
  return RUN_MINIMAP[runStateOf(node)].fill;
}

function runMiniMapStroke(node: { data?: unknown }): string {
  return RUN_MINIMAP[runStateOf(node)].stroke;
}

/** What the legend explains, in the order a run produces them. `Proposed` (the
 *  prototype's fifth entry) is missing on purpose: B1's proposed nodes do not
 *  exist yet, and a legend entry for a colour the canvas cannot draw is a
 *  promise it cannot keep — the same reason E2 did not build `ghost`. */
const LEGEND: ReadonlyArray<{ state: TileRunState; label: string }> = [
  { state: 'queued', label: 'Queued' },
  { state: 'running', label: 'Running' },
  { state: 'succeeded', label: 'Done' },
  { state: 'failed', label: 'Failed' },
  { state: 'skipped', label: 'Skipped' },
];

/**
 * E3 — the key to the colours, on screen only while there are colours to
 * explain.
 *
 * Six tile states and six edge states are more vocabulary than a canvas can
 * teach by example, and the two that matter most (`queued` and `skipped`) are
 * the two the wire cannot report and nobody has seen before. A permanent
 * legend would be chrome taxed on every session for a lesson learned once; one
 * that arrives with the first run is help.
 */
function RunLegend() {
  return (
    <div
      aria-label="Run state legend"
      /* Minimap width, so the corner stays one column rather than a stack of
         three widths. */
      style={{ width: MINIMAP_W }}
      className="pointer-events-auto grid grid-cols-2 gap-x-2 gap-y-1 rounded-md border border-line-2 bg-surface/95 px-2 py-1.5 text-xs leading-tight text-ink-2 backdrop-blur"
    >
      {LEGEND.map(({ state, label }) => (
        <span key={state} className="flex items-center gap-1.5">
          <span
            aria-hidden
            className={cn(
              'h-2.5 w-2.5 shrink-0 rounded-sm border-2',
              // Dashed for the two absences, solid for the three outcomes —
              // the same distinction the tiles draw, at 10px.
              (state === 'queued' || state === 'skipped') && 'border-dashed',
            )}
            style={{
              backgroundColor: RUN_MINIMAP[state].fill,
              borderColor: RUN_MINIMAP[state].stroke,
            }}
          />
          {label}
        </span>
      ))}
    </div>
  );
}
