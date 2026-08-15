/**
 * Canvas node — a 72×72 icon tile with its name on a pill below it.
 *
 * It used to be a 190px card carrying an icon, a title, a subtitle, an id row
 * and a lint banner. A canvas of those is a canvas of paragraphs: at eight
 * steps you are reading, not seeing, and the shape of the workflow — the thing
 * the canvas exists to show — is buried in text. The tile inverts that. Colour
 * and drawing carry identity, the pill carries the name, and everything else
 * is a badge, a chip, or nothing at all.
 *
 * ## Geometry is constant
 *
 * 72×72, radius 18, in every single state. Selection is a ring, a shadow and a
 * GPU `transform: scale()`; run outcomes swap the border *colour and width*
 * within the same box. Nothing here ever changes layout size, so the label pill
 * never reflows and a row of tiles never shifts as a run walks through it.
 *
 * ## Badge corners — one badge per corner, fixed
 *
 *     top-left      pinned
 *     top-right     lint / warning
 *     bottom-right  run status (running · succeeded · failed)
 *     bottom-left   RESERVED — the note affordance (deferred: `NodeInstance`
 *                   has no UI-metadata field, so a note is a FlowDefinition
 *                   schema change, not presentation). Left empty on purpose so
 *                   notes can land later without a redesign.
 *
 * Trigger health is the one signal that is *not* a corner badge — it is a
 * status dot on the label pill, because it describes the trigger's standing
 * over time rather than this run, and the corners are about this run.
 *
 * ## State precedence — exactly one state is active
 *
 *     running > errored > warning > selected > succeeded > hover > idle
 *
 * A step that failed while selected reads as failed. Selection is recoverable
 * information (you clicked it, you know); a failure is not.
 *
 * ## Ports
 *
 * Unchanged in behaviour from the card: data ports (`main`/`error`) enter left
 * and leave right, `ai_*` cluster ports enter at the bottom and leave from the
 * top, accents from `PORT_COLORS`. Only the box they are anchored to changed.
 */

import { Handle, Position, useStore, type NodeProps } from '@xyflow/react';
import { useQuery } from '@tanstack/react-query';
import { memo, useEffect, useState } from 'react';
import { Link } from 'react-router';

import { listFlows } from '../lib/flows';
import { listKnowledgeBases } from '../lib/knowledge';
import { cn } from '../lib/utils';
import { useCanvasActions } from './canvas-actions';
import { canvasTapProps, counterScaleStyle, useCanvasCounterScale } from './canvas-touch';
import type { CanvasNode } from './convert';
import { isKnowledgeBound, knowledgeSubtitle } from './knowledge-nodes';
import { formatStepDuration } from './last-run';
import { isChildFlowStep, subflowSubtitle, type SubflowSummary } from './subflow-nodes';
import { Glyph, NodeIcon } from './node-icons';
import { DATA_PORT_TYPES, PORT_COLORS } from './ports';
import { splitTags, tileTags } from './tile-tags';
import { LABEL_COLLAPSE_ZOOM, TILE_RADIUS, TILE_SIZE, tileFor } from './tiles';
import { TONE_DOT, healthBadge } from './trigger-health';
import type { PortSpec, RunStatus } from './types';

/** The icon:tile ratio. 44 on 72 — an earlier 30px read as timid, a decorative
 *  mark on a coloured square rather than the thing the tile is *of*. */
const ICON_SIZE = 44;

type TileState =
  | 'running'
  | 'errored'
  | 'warn'
  | 'selected'
  | 'succeeded'
  | 'idle';

/** The single active state, in precedence order (see the header). `hover` is
 *  left to CSS — it is the one state that doesn't need to beat anything. */
function tileState(runStatus: RunStatus, lint: boolean, selected: boolean): TileState {
  if (runStatus === 'running') return 'running';
  if (runStatus === 'failed') return 'errored';
  if (lint) return 'warn';
  if (selected) return 'selected';
  if (runStatus === 'succeeded') return 'succeeded';
  return 'idle';
}

/** Border and shadow per state. Outcome borders are **3px whole pixels**:
 *  Chrome floors fractional widths, so a 2.5px "bold" border rendered
 *  indistinguishable from the resting hairline and the whole signal was lost.
 *  The resting border is a plain 1px for the same reason — `1.5px` computes to
 *  1px anyway, and a class that lies about its own value is worse than one
 *  that doesn't. Widths never move the box: `box-sizing: border-box` means the
 *  1px→3px swap happens inside the same constant 72×72. */
const STATE_CLASS: Record<TileState, string> = {
  running: 'border-[3px] border-brand tamtree-tile-running',
  errored: 'border-[3px] border-danger shadow-[0_0_0_3px_var(--danger-soft)]',
  warn: 'border-[3px] border-warn',
  selected: 'border border-brand shadow-[0_0_0_2px_var(--brand),var(--shadow-pop)] scale-[1.06]',
  succeeded: 'border-[3px] border-good',
  idle: 'border hover:border-brand hover:shadow-[0_0_0_1px_var(--brand)]',
};

function offsetPercent(index: number, count: number): string {
  return `${((index + 1) / (count + 1)) * 100}%`;
}

/** Exported so `SubflowGroupNode` draws the *same* handles from the same
 *  manifest: an expanded step keeps its id and its ports, which is what lets
 *  the frame inherit every edge without a single connection being rewritten.
 *  Two copies of this convention is how those edges would drift apart. */
export function PortHandle({
  port,
  index,
  count,
  direction,
  labeled,
}: {
  port: PortSpec;
  index: number;
  count: number;
  direction: 'in' | 'out';
  labeled: boolean;
}) {
  const isData = DATA_PORT_TYPES.has(port.type);
  const position = isData
    ? direction === 'in'
      ? Position.Left
      : Position.Right
    : direction === 'in'
      ? Position.Bottom
      : Position.Top;
  const offset = offsetPercent(index, count);
  const placement =
    position === Position.Left || position === Position.Right
      ? { top: offset }
      : { left: offset };

  return (
    <>
      <Handle
        id={`${direction}-${port.name}`}
        type={direction === 'in' ? 'target' : 'source'}
        position={position}
        title={`${port.name} (${port.type})`}
        style={{
          ...placement,
          width: 10,
          height: 10,
          background: 'var(--surface)',
          border: `2px solid ${PORT_COLORS[port.type]}`,
        }}
      />
      {/* Multi-port labels sit *outside* the tile now — inside a 72px box they
          would collide with the icon. They keep their existing geometry
          (offset along the edge, centred on the handle), only the anchor
          changed. */}
      {labeled && (
        <span
          className="pointer-events-none absolute whitespace-nowrap text-xs font-semibold text-ink-3"
          style={
            position === Position.Right
              ? { left: TILE_SIZE + 8, top: offset, transform: 'translateY(-50%)' }
              : position === Position.Left
                ? { right: TILE_SIZE + 8, top: offset, transform: 'translateY(-50%)' }
                : position === Position.Bottom
                  ? { left: offset, top: TILE_SIZE + 8, transform: 'translateX(-50%)' }
                  : { left: offset, bottom: TILE_SIZE + 8, transform: 'translateX(-50%)' }
          }
        >
          {port.name}
        </span>
      )}
    </>
  );
}

/** One corner badge. 19px circles ringed in the canvas colour so they read as
 *  applied *to* the tile rather than floating beside it. */
function Badge({
  corner,
  className,
  title,
  role,
  ariaLabel,
  children,
}: {
  corner: 'tl' | 'tr' | 'br';
  className: string;
  title?: string;
  role?: string;
  ariaLabel?: string;
  children: React.ReactNode;
}) {
  const place =
    corner === 'tl'
      ? '-left-[7px] -top-[7px]'
      : corner === 'tr'
        ? '-right-[7px] -top-[7px]'
        : '-right-[7px] -bottom-[7px]';
  return (
    <span
      role={role}
      aria-label={ariaLabel}
      title={title}
      className={cn(
        'absolute z-[2] flex h-[19px] w-[19px] items-center justify-center rounded-full border-2 border-page',
        place,
        className,
      )}
    >
      {children}
    </span>
  );
}

/** W2: the same 1s-resolution clock `RunChip` ticks the header with, scoped
 *  to one node — starts and stops with the step, not the component's own
 *  mount/unmount. */
function useTickingElapsed(startedAt: number | null | undefined): string | null {
  const active = startedAt != null;
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!active) return;
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [active]);
  return active ? formatStepDuration(Math.max(0, now - startedAt)) : null;
}

export const TamtreeNode = memo(function TamtreeNode({ data, selected }: NodeProps<CanvasNode>) {
  const {
    instance,
    manifest,
    runStatus,
    pinned,
    health,
    lintMessage,
    runError,
    runId,
    startedAt,
    entering,
    expansion,
  } = data;
  const tile = manifest ? tileFor(manifest) : tileFor({ category: '', kind: 'action' });
  const state = tileState(runStatus, Boolean(lintMessage), Boolean(selected));
  // W2: only while this step is actually running — a step that already
  // finished has no "elapsed" left to tick, whatever `startedAt` still holds.
  const elapsed = useTickingElapsed(runStatus === 'running' ? startedAt : null);

  // Below `LABEL_COLLAPSE_ZOOM` the pill's text is unreadable anyway, so it
  // becomes a single letter. Subscribing to the transform here (rather than
  // threading zoom down from FlowCanvas) keeps the read local; React Flow's
  // store is already the source of truth and only re-renders on change.
  const zoom = useStore((store) => store.transform[2]);
  const collapsed = zoom < LABEL_COLLAPSE_ZOOM;
  // F1: a control declared at 44px paints at `44 × zoom`, so at the ~0.65
  // `fitView` lands on in iPad portrait it is 28.6px — under the floor. The
  // control counter-scales; the tile does not, because the tile shrinking is
  // the whole point of zooming out.
  const counter = useCanvasCounterScale();
  const { onAddAfter } = useCanvasActions();

  // P12.2 TR10e: only registered triggers carry health, so the dot's presence
  // is itself the "this is live" signal.
  const badge = health ? healthBadge(health) : null;
  // P9.3: a KB-bound step names the base it is bound to — "indexes into
  // Support docs" is the fact somebody scanning a canvas needs. `enabled`
  // keeps a flow with no knowledge step from fetching the list at all; every
  // node that does want it shares one query, so a canvas of ten makes one
  // request.
  const bound = isKnowledgeBound(instance.type);
  const bases = useQuery({
    queryKey: ['knowledge-bases'],
    queryFn: listKnowledgeBases,
    enabled: bound,
  });
  const knowledge = bound
    ? knowledgeSubtitle(
        instance.type,
        instance.params.kb_id,
        new Map((bases.data?.items ?? []).map((kb) => [kb.id, kb.name])),
      )
    : null;

  // Phase 2 T2.1: a child-flow step names the flow it runs and how big it is —
  // "Enrich leads · 7 steps". Until now the child's name was not on the canvas
  // at all, so a Loop was an anonymous tile. Same `enabled`-gated single-query
  // shape as the KB read above, and `['flows']` is the key
  // `LoopBodyReferenceControl` already uses, so this adds no request.
  const childFlow = isChildFlowStep(instance.type);
  const flows = useQuery({ queryKey: ['flows'], queryFn: () => listFlows(), enabled: childFlow });
  const childFlows = flows.data
    ? new Map<string, SubflowSummary>(
        flows.data.items.map((item) => [
          item.id,
          { name: item.name, steps: item.definition?.nodes?.length ?? 0 },
        ]),
      )
    : null;
  const subtitle = childFlow
    ? subflowSubtitle(instance.type, instance.params, childFlows)
    : knowledge
      ? { text: knowledge, tone: 'normal' as const }
      : null;

  /* The pill names the *instance*, not the type. Three "Set Fields" steps are
     distinguishable only by their ids — which are also what expressions
     reference (`$node("seed")`) — so the id is the useful label and the type
     is carried by the icon, the colour and the tooltip. The old card showed
     both, which is exactly the paragraph the tile is getting rid of. */
  const typeName = manifest?.display_name ?? instance.type;
  const label = instance.id;
  const tooltip = `${typeName} · ${instance.id}`;
  const { shown, overflow } = splitTags(tileTags(instance));

  const inputs = manifest?.inputs ?? [];
  const outputs = manifest?.outputs ?? [];
  const dataIn = inputs.filter((port) => DATA_PORT_TYPES.has(port.type));
  const aiIn = inputs.filter((port) => !DATA_PORT_TYPES.has(port.type));
  const dataOut = outputs.filter((port) => DATA_PORT_TYPES.has(port.type));
  // Only a step that can feed another one offers to add one after it. A
  // Respond to Webhook has no main output, and a `+` there would open a picker
  // whose every choice fails to connect.
  const hasMainOut = outputs.some((port) => port.name === 'main');
  const aiOut = outputs.filter((port) => !DATA_PORT_TYPES.has(port.type));

  return (
    /* The wrapper is exactly the tile. Everything below it is absolutely
       positioned and so contributes nothing to React Flow's measured node
       size — which is what keeps edges anchored to the tile's edges and keeps
       a long name from changing where a connection lands. */
    <div className="group relative" style={{ width: TILE_SIZE, height: TILE_SIZE }}>
      <div
        data-state={state}
        title={tooltip}
        className={cn(
          'relative flex h-full w-full items-center justify-center border-solid',
          'transition-[transform,box-shadow,border-color,border-width] duration-short ease-standard',
          STATE_CLASS[state],
          /* The entrance scales *this* box, never the wrapper. React Flow
             measures each handle's offset inside the node element, so a
             transform on anything the handles sit inside is measured along
             with them — and a tile caught mid-entrance anchors its edges
             inside itself, permanently. The handles are siblings of this div,
             so they are out of its way. */
          entering && 'tamtree-tile-in',
          /* The entrance scales *this* box, never the wrapper. React Flow
             measures each handle's offset inside the node element, so a
             transform on anything the handles sit inside is measured along
             with them — and a tile caught mid-entrance anchors its edges
             inside itself, permanently. The handles are siblings of this div,
             so they are out of its way. */
        )}
        style={{
          borderRadius: TILE_RADIUS,
          background: tile.soft,
          color: tile.ink,
          /* The resting border is the category ink dialled well back, so nine
             categories side by side read as one system rather than nine
             alerts. Set inline (not as a class) so the state classes above,
             which set `border-color`, always win. */
          ...(state === 'idle' || state === 'selected'
            ? { borderColor: `color-mix(in srgb, ${tile.ink} 30%, transparent)` }
            : {}),
        }}
      >
        <NodeIcon type={instance.type} manifest={manifest} size={ICON_SIZE} />

        {/* -- badges: one per corner, ever (see header) -------------------- */}
        {pinned && (
          <Badge
            corner="tl"
            title="Test runs reuse this step’s pinned output"
            ariaLabel="Pinned"
            role="img"
            className="border-page bg-surface text-ink-3"
          >
            <Glyph name="pin" size={10} strokeWidth={2} />
          </Badge>
        )}
        {lintMessage && (
          <Badge corner="tr" role="alert" title={lintMessage} ariaLabel={lintMessage} className="bg-warn text-white">
            <Glyph name="warn" size={11} strokeWidth={2.4} />
          </Badge>
        )}
        {runStatus === 'running' && (
          <Badge corner="br" role="status" ariaLabel="Running" className="bg-brand text-white">
            <span className="h-[11px] w-[11px] animate-spin rounded-full border-2 border-white/40 border-t-white" />
          </Badge>
        )}
        {runStatus === 'succeeded' && (
          <Badge corner="br" role="status" ariaLabel="Succeeded" className="bg-good text-white">
            <Glyph name="check" size={11} strokeWidth={2.6} />
          </Badge>
        )}
        {runStatus === 'failed' && (
          <Badge corner="br" role="status" ariaLabel="Failed" className="bg-danger text-white">
            <Glyph name="cross" size={10} strokeWidth={2.6} />
          </Badge>
        )}
        {/* bottom-left is reserved for the note affordance — see header. */}
      </div>

      {/* The trailing `+`: add the next step from the step it follows.
          T4.3 made adding `+`-driven, but every `+` was a *global* one — the
          floating Add step, ⌘K, an edge's insert — and the anchor was
          whatever happened to be selected. On a canvas with a branch that is
          a guess. Here the anchor is the tile you pressed, so "and then…" is
          one gesture from the step you are reading.

          Visible on the selected tile always, and on hover for a mouse. Not
          on every tile at rest: a canvas of twelve steps would carry twelve
          plus buttons, which is the node-library rail's clutter in a new
          place. Counter-scaled like every other canvas control (F1). */}
      {onAddAfter && hasMainOut && !collapsed && (
        <button
          type="button"
          data-testid="add-after"
          aria-label={`Add a step after ${label}`}
          title={`Add a step after ${label}`}
          onClick={(event) => {
            event.stopPropagation();
            onAddAfter(instance.id);
          }}
          {...canvasTapProps(() => onAddAfter(instance.id))}
          style={{
            left: TILE_SIZE + 10,
            top: TILE_SIZE / 2 - 14,
            ...counterScaleStyle(counter, 'left center'),
          }}
          className={cn(
            'canvas-counter nodrag nopan absolute z-[4] flex size-7 items-center justify-center rounded-full',
            'border border-line-2 bg-surface text-ink-2 shadow-pop',
            'transition-opacity duration-short ease-standard hover:bg-hover hover:text-ink',
            'pointer-coarse:size-11',
            selected ? 'opacity-100' : 'opacity-0 group-hover:opacity-100 focus-visible:opacity-100',
          )}
        >
          <span className="text-base leading-none">+</span>
        </button>
      )}

      {/* -- the name, on a pill below the tile ---------------------------- */}
      <div
        className="pointer-events-none absolute left-1/2 z-[3] flex -translate-x-1/2 flex-col items-center gap-[5px]"
        style={{ top: TILE_SIZE + 12 }}
      >
        <span
          className={cn(
            'flex max-w-[150px] items-center gap-1 rounded-btn border border-line-2 bg-surface px-[9px] py-[3.5px]',
            'text-sm font-[650] leading-none tracking-[-0.012em] text-ink',
            collapsed ? 'justify-center' : 'whitespace-nowrap',
          )}
          title={tooltip}
        >
          {/* Zoomed out, the pill's text is unreadable — so it says one letter
              and the tiles carry the shape of the workflow on their own. */}
          <span className={collapsed ? '' : 'truncate'}>{collapsed ? label.charAt(0) : label}</span>
          {badge && !collapsed && (
            <span
              role="status"
              aria-label={`Trigger: ${badge.label}`}
              title={badge.tooltip}
              className={cn('h-2 w-2 shrink-0 rounded-full', TONE_DOT[badge.tone])}
            />
          )}
        </span>

        {/* The KB a knowledge step is bound to, or the flow a child-flow step
            runs — a second, quieter pill. It is the one subtitle worth the
            vertical space: which base this step reads or writes, or which
            child it runs, is not derivable from anything else on screen. A
            dangling child reference is the one state that speaks up in danger
            tone; it will not resolve itself. */}
        {subtitle && !collapsed && (
          <span
            className={cn(
              'max-w-[150px] truncate rounded-sm px-[7px] py-[2px] text-xs font-medium',
              subtitle.tone === 'danger'
                ? 'bg-danger-soft text-danger-ink'
                : 'bg-surface-2 text-ink-2',
            )}
            title={subtitle.text}
          >
            {subtitle.text}
          </span>
        )}

        {/* T2.9: the visible way to expand a child flow in place. Double-tap
            and the context menu do the same thing; a canvas that only reveals
            a feature to whoever guesses to double-tap has not shipped it.
            ≥44px on a coarse pointer, and `nodrag`/`nopan` so tapping it never
            starts a canvas gesture. */}
        {expansion?.refused && !collapsed && (
          <span className="max-w-[150px] truncate rounded-sm bg-warn-soft px-[7px] py-[2px] text-xs font-medium text-warn-ink">
            {expansion.refused}
          </span>
        )}

        {expansion && !expansion.refused && !collapsed && (
          <button
            type="button"
            aria-expanded={expansion.expanded}
            data-testid="subflow-expand"
            onClick={(event) => {
              event.stopPropagation();
              expansion.onToggle();
            }}
            // F3: a tap never became a click inside the canvas — React Flow
            // preventDefaults the touch sequence to own panning.
            {...canvasTapProps(expansion.onToggle)}
            style={counterScaleStyle(counter, 'top center')}
            className="canvas-counter nodrag nopan pointer-events-auto rounded-sm bg-surface-2 px-[7px] py-[2px] text-xs font-medium text-ink-2 hover:bg-hover hover:text-ink pointer-coarse:h-11 pointer-coarse:px-3"
          >
            {expansion.expanded ? 'Collapse ▴' : 'Expand ▾'}
          </button>
        )}

        {!collapsed && shown.length > 0 && (
          <span className="flex flex-nowrap items-center gap-1">
            {shown.map((tag) => (
              <span
                key={tag}
                title={tag}
                style={{ background: tile.soft, color: tile.ink }}
                className={cn(
                  'max-w-[108px] overflow-hidden text-ellipsis whitespace-nowrap rounded-sm px-[7px] py-[2px]',
                  'text-xs font-bold leading-[1.5]',
                  // A hairline from the tag's own ink: without it the neutral
                  // Data wash has no edge at all and stops reading as a pill.
                  'border border-[color-mix(in_srgb,currentColor_22%,transparent)]',
                )}
              >
                {tag}
              </span>
            ))}
            {overflow.length > 0 && (
              <span
                title={overflow.join(' · ')}
                className="rounded-sm border border-line-2 bg-surface px-[7px] py-[2px] text-xs font-bold leading-[1.5] tabular-nums text-ink-3"
              >
                +{overflow.length}
              </span>
            )}
          </span>
        )}

        {/* W2: a ticking elapsed while this step actually runs — "1.2s",
            refreshed once a second like `RunChip`. The br corner badge stays
            the spinner (a 19px circle can't hold text); this is what tells you
            *how long*, live, rather than after the fact. */}
        {elapsed && !collapsed && (
          <span
            role="status"
            aria-label={`Running for ${elapsed}`}
            className="rounded-sm bg-surface-2 px-[7px] py-[2px] text-xs font-semibold tabular-nums text-ink-2"
          >
            {elapsed}
          </span>
        )}

        {/* W1: this step's last finished-run telemetry — "ran 2m ago · 180ms ·
            $0.002". History only: suppressed while this session's own run is
            actively running this node (the badge/spinner owns the canvas
            during a run), and returns the moment it stops. Selection-driven
            first, same `opacity-100`/`group-hover` split as the trailing `+`
            — a tablet's tap selects; a mouse can also just hover. */}
        {data.lastRun && !collapsed && runStatus !== 'running' && (
          <span
            role="status"
            title={data.lastRun.label}
            className={cn(
              'max-w-[150px] truncate rounded-sm px-[7px] py-[2px] text-xs font-medium tabular-nums',
              'transition-opacity duration-short ease-standard',
              data.lastRun.tone === 'danger'
                ? 'bg-danger-soft text-danger-ink'
                : 'bg-surface-2 text-ink-2',
              selected ? 'opacity-100' : 'opacity-0 group-hover:opacity-100',
            )}
          >
            {data.lastRun.label}
          </span>
        )}

        {/* A failure states itself on the canvas rather than in a tooltip: the
            whole point of a red tile is that you then need to know *what*, and
            hunting for it in a hover is the worst version of that. Deliberately
            not mirrored as field-level highlighting in the inspector — one
            error surface, not two. */}
        {runStatus === 'failed' && runError && !collapsed && (
          <span className="pointer-events-auto max-w-[250px] rounded-btn border border-danger-soft bg-danger-soft px-[10px] py-[6px] text-center">
            <span className="block text-xs font-semibold leading-[1.4] text-danger-ink">
              {runError}
            </span>
            {runId && (
              <Link
                to={`/runs/${runId}`}
                className="mt-1 inline-block text-xs font-bold text-danger hover:underline"
              >
                Open trace →
              </Link>
            )}
          </span>
        )}
      </div>

      {dataIn.map((port, index) => (
        <PortHandle
          key={`in-${port.name}`}
          port={port}
          index={index}
          count={dataIn.length}
          direction="in"
          labeled={false}
        />
      ))}
      {dataOut.map((port, index) => (
        <PortHandle
          key={`out-${port.name}`}
          port={port}
          index={index}
          count={dataOut.length}
          direction="out"
          labeled={dataOut.length > 1}
        />
      ))}
      {aiIn.map((port, index) => (
        <PortHandle
          key={`in-${port.name}`}
          port={port}
          index={index}
          count={aiIn.length}
          direction="in"
          labeled={aiIn.length > 1}
        />
      ))}
      {aiOut.map((port, index) => (
        <PortHandle
          key={`out-${port.name}`}
          port={port}
          index={index}
          count={aiOut.length}
          direction="out"
          labeled={false}
        />
      ))}
    </div>
  );
});
