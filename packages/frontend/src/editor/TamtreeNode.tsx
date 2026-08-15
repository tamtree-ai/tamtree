/**
 * Canvas node — a 60×60 icon tile with its name as plain text below it.
 *
 * It used to be a 190px card carrying an icon, a title, a subtitle, an id row
 * and a lint banner. A canvas of those is a canvas of paragraphs: at eight
 * steps you are reading, not seeing, and the shape of the workflow — the thing
 * the canvas exists to show — is buried in text. The tile inverts that. Colour
 * and drawing carry identity, the name and a single meta line carry the rest,
 * and everything else is a badge, a chip, or nothing at all.
 *
 * ## Geometry is constant
 *
 * 60×60, radius 18, in every single state (W2.5: down from 72, and selection
 * no longer scales — "Workflow Canvas 03" is the literal form here, see the
 * subproject plan's "three decisions"). Run outcomes swap the border *colour
 * and width* within the same box; selection swaps the border colour and adds a
 * ring shadow. Nothing here ever changes layout size, so the label stack below
 * never reflows and a row of tiles never shifts as a run walks through it.
 *
 * ## Badge corners — one badge per corner, fixed
 *
 *     top-left      pinned (always visible — pinning changes what a test run
 *                   does, so unlike the mock's hover-gated notes badge it
 *                   cannot be hover-gated)
 *     top-right     run status — a small coloured dot (ready · running ·
 *                   succeeded · failed), per the mock's own corner
 *     bottom-right  lint / warning — the TriangleAlert glyph itself, inset
 *                   from the tile edge (no filled circle, no knockout
 *                   border). Status owns the circular-dot vocabulary;
 *                   doubling it here for a sentence-long lint made the
 *                   corner read as a second status chip.
 *     bottom-left   note — a small `StickyNote` badge when `instance.note` is
 *                   non-empty (W4), title/aria-label carry the note text
 *                   itself rather than a generic label (there is no separate
 *                   surface to read the full note from except the inspector).
 *
 * Trigger health is the one signal that is *not* a corner badge — it is a
 * status dot inline after the name, because it describes the trigger's
 * standing over time rather than this run, and the corners are about this run.
 *
 * ## State precedence — exactly one state is active
 *
 *     running > errored > selected > succeeded > hover > idle
 *
 * A step that failed while selected reads as failed. Selection is recoverable
 * information (you clicked it, you know); a failure is not. Lint is not a
 * tile state — the TriangleAlert glyph carries it, and the border stays the
 * category ink (idle) or the run outcome (green / red). Painting lint as a
 * whole-tile `--warn` border made a flagged agent look like a different
 * kind of step.
 *
 * ## Ports
 *
 * Unchanged in behaviour from the card: data ports (`main`/`error`) enter left
 * and leave right, `ai_*` cluster ports enter at the bottom and leave from the
 * top, accents from `PORT_COLORS`. Only the box they are anchored to changed.
 */

import { Handle, Position, useNodeConnections, useStore, type NodeProps } from '@xyflow/react';
import { useQuery } from '@tanstack/react-query';
import { Pin, StickyNote, TriangleAlert } from 'lucide-react';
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
import { NodeIcon } from './node-icons';
import { DATA_PORT_TYPES, PORT_COLORS } from './ports';
import { splitTags, tileTags } from './tile-tags';
import { LABEL_COLLAPSE_ZOOM, TILE_RADIUS, TILE_SIZE, tileFor, tileWash } from './tiles';
import { TONE_DOT, healthBadge } from './trigger-health';
import type { PortSpec, RunStatus } from './types';

/** The icon:tile ratio. W2.5: 26 on 60 (was 44 on 72) — the mock's own value.
 *  The ratio drops from 61% to 43%, which is what gives the mock's tile its
 *  airy, less-cramped feel next to the old icon-filled square. */
const ICON_SIZE = 26;

type TileState =
  | 'running'
  | 'errored'
  | 'selected'
  | 'succeeded'
  | 'idle';

/** The single active state, in precedence order (see the header). `hover` is
 *  left to CSS — it is the one state that doesn't need to beat anything.
 *  Lint is not in this list: it never owns the border. */
function tileState(runStatus: RunStatus, selected: boolean): TileState {
  if (runStatus === 'running') return 'running';
  if (runStatus === 'failed') return 'errored';
  if (selected) return 'selected';
  if (runStatus === 'succeeded') return 'succeeded';
  return 'idle';
}

/** Border and shadow per state. Outcome borders (running/errored/
 *  succeeded) are **3px whole pixels** and untouched by W2.5 — the mock never
 *  covers run-outcome colouring at all (its own states are told apart only by
 *  the status dot and the running halo), so this stays the vocabulary Tamtree
 *  already had. Chrome floors fractional widths, so a 2.5px "bold" border
 *  rendered indistinguishable from the resting hairline and the whole signal
 *  was lost. Widths never move the box: `box-sizing: border-box` means the
 *  1px→3px swap happens inside the same constant 60×60.
 *
 *  Idle and selected *are* the mock's geometry, with one deliberate deviation
 *  (W2.6, D5 in the subproject spec): the mock only rings its *selected* tile
 *  (the "Classifier" node in its own screenshot) — the user wants that
 *  treatment on every tile, tinted per category rather than one flat accent.
 *  So idle now carries a genuine 2px border in the tile's own ink
 *  (`border-current`, resolving against the `color: tile.ink` set below) plus
 *  a 4px ring at 16% of that ink; selected keeps its own 2px *brand* border —
 *  a different colour is still the fastest way to tell "this one" from "every
 *  category" — but needs a visibly stronger ring (5px at ~28%) plus the
 *  mock's constant lift to still read as distinct now that idle tiles ring
 *  too. `currentColor` (not a template string) is what lets these stay static
 *  Tailwind classes rather than per-render inline shadow strings.
 *
 *  `succeeded` and `errored` also carry the same 4px ring idle does (added
 *  after launch: without one, a completed tile's border sits flush at the
 *  true edge while every idle tile floats a halo outside it, so the crisp
 *  outcome border read as *inset* relative to its idle neighbours instead of
 *  flush — the opposite of the emphasis a finished run should get). Ring
 *  colour is `color-mix(… 16%, transparent)` off the outcome colour itself
 *  (`--good`/`--danger`), matching idle's formula exactly — **not** the
 *  `-soft` tokens: those are pre-mixed near-white pastels (`--good-soft`
 *  renders barely distinguishable from `--canvas-bg`) meant for opaque fills
 *  like the failure-text badge below, so using one as a shadow colour renders an
 *  almost-invisible near-white ring on the near-white canvas — confirmed via
 *  computed styles in a live run: the rule applied, the ring just wasn't
 *  there to see. `color-mix` against a saturated source is what makes idle's
 *  ring visible at 16%; do not swap back to a `-soft` token here. */
const STATE_CLASS: Record<TileState, string> = {
  running: 'border-[3px] border-brand tamtree-tile-running',
  errored:
    'border-[3px] border-danger shadow-[0_0_0_4px_color-mix(in_srgb,var(--danger)_16%,transparent)]',
  selected:
    'border-2 border-brand -translate-y-0.5 shadow-[0_0_0_5px_rgba(var(--brand-rgb),.28),0_10px_22px_-8px_rgba(17,24,39,.22)]',
  succeeded:
    'border-[3px] border-good shadow-[0_0_0_4px_color-mix(in_srgb,var(--good)_16%,transparent)]',
  idle:
    'border-2 border-current shadow-[0_0_0_4px_color-mix(in_srgb,currentColor_16%,transparent),0_4px_12px_-6px_rgba(17,24,39,.18)] hover:shadow-[0_0_0_4px_color-mix(in_srgb,currentColor_16%,transparent),0_10px_22px_-8px_rgba(17,24,39,.26)] hover:-translate-y-0.5',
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
  ink,
}: {
  port: PortSpec;
  index: number;
  count: number;
  direction: 'in' | 'out';
  labeled: boolean;
  /** W2.5: the tile's category ink, for the "out" border rule below. Omitted
   *  by `SubflowGroupNode` (a frame, not a tile) — its ports just keep the
   *  neutral `PORT_COLORS.main` they always had. */
  ink?: string;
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
  /* W2.5: 11×11 (was 10). The *in* border keeps `PORT_COLORS.main`, which
     W2.6 moved onto the mock's own literal in-port grey (`--port-in`, was
     `--ink-3` — see `ports.ts`).
     The *out* border on a data port takes the category ink instead — a new
     rule the mock introduces — so the port you leave from reads as "this
     step", not as a generic data-port grey. `error`/`ai_*` ports keep their
     own semantic colour (danger red, brand) in both directions; that
     distinction predates the mock and isn't something it covers. */
  const borderColor = direction === 'out' && port.type === 'main' && ink ? ink : PORT_COLORS[port.type];
  /* The mock's 10.5px standoff: an 11px dot at `-16px` on the axis-normal
     side has its centre 10.5px outside the tile edge. Only the two data
     directions (left/right) get the explicit offset — the `ai_*` cluster
     ports (top/bottom) aren't part of the mock's model and keep React Flow's
     own default placement. */
  const standoff =
    position === Position.Left
      ? { left: -16 }
      : position === Position.Right
        ? { right: -16 }
        : {};

  return (
    <>
      <Handle
        id={`${direction}-${port.name}`}
        type={direction === 'in' ? 'target' : 'source'}
        position={position}
        title={`${port.name} (${port.type})`}
        style={{
          ...placement,
          ...standoff,
          width: 11,
          height: 11,
          background: 'var(--surface)',
          border: `2px solid ${borderColor}`,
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

/** A corner badge. Each caller supplies its own `placement` (position, size,
 *  radius) as a literal Tailwind string — pinned is the mock's 22px/radius-7
 *  knockout, note is a 19px circle, lint is a 14px inset glyph with no
 *  chrome — so there is no shared geometry to derive from the corner alone.
 *
 *  `tooltip`, when given, layers a rich hover/focus bubble. Status dots keep
 *  the native `title` (their label is one word: Ready / Succeeded / Failed);
 *  lint copy is a sentence, so the bubble is the only hover surface — a
 *  native `title` on the same element would fire a second OS tooltip on
 *  top of it. Reuses `components/ui/tooltip.tsx`'s markup rather than that
 *  component itself: `Tooltip` wraps its trigger in an extra `position:
 *  relative` span, which would split this badge's position/role/testable
 *  classes across two elements; kept to one element here so every existing
 *  query against the badge itself still resolves.
 *
 *  `chrome` (default true) is the knockout circle pin/note still use. Lint
 *  passes false so only the glyph shows. */
function Badge({
  placement,
  className,
  title,
  role,
  ariaLabel,
  tooltip,
  chrome = true,
  children,
}: {
  placement: string;
  className: string;
  title?: string;
  role?: string;
  ariaLabel?: string;
  tooltip?: string;
  chrome?: boolean;
  children: React.ReactNode;
}) {
  const [tooltipOpen, setTooltipOpen] = useState(false);
  return (
    <span
      role={role}
      aria-label={ariaLabel}
      title={title}
      tabIndex={tooltip ? 0 : undefined}
      onMouseEnter={tooltip ? () => setTooltipOpen(true) : undefined}
      onMouseLeave={tooltip ? () => setTooltipOpen(false) : undefined}
      onFocus={tooltip ? () => setTooltipOpen(true) : undefined}
      onBlur={tooltip ? () => setTooltipOpen(false) : undefined}
      className={cn(
        'absolute z-[2] flex items-center justify-center',
        chrome && 'border-2 border-page',
        placement,
        className,
      )}
    >
      {children}
      {tooltip && (
        <span
          role="tooltip"
          className={cn(
            'glass pointer-events-none absolute bottom-[calc(100%+8px)] left-1/2 z-40 w-[220px] -translate-x-1/2 rounded-md border border-line-2 px-3 py-2.5 text-left text-xs leading-[1.45] font-normal text-ink shadow-pop transition-[opacity,transform] duration-[var(--fast)] [transition-timing-function:var(--ease)]',
            tooltipOpen ? 'translate-y-0 opacity-100' : 'translate-y-[3px] opacity-0',
          )}
        >
          {tooltip}
        </span>
      )}
    </span>
  );
}

/** W2.5: the run-status corner badge, restyled to the mock's small coloured
 *  dot (was a 19px icon-in-circle spinner/check/cross). Colour and the
 *  running pulse carry the state at this size; the icon didn't survive the
 *  tile shrink well and the mock doesn't use one. The accessible role and
 *  label are unchanged — `Running`/`Succeeded`/`Failed` still announce. */
function StatusDot({ color, label, pulse = false }: { color: string; label: string; pulse?: boolean }) {
  return (
    <span
      role="status"
      aria-label={label}
      title={label}
      className={cn(
        'absolute -right-[4px] -top-[4px] z-[2] h-[13px] w-[13px] rounded-full border-[2.5px] border-page',
        pulse && 'tamtree-status-pulse',
      )}
      style={{ background: color, boxShadow: `0 0 0 2px color-mix(in srgb, ${color} 22%, transparent)` }}
    />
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
  const state = tileState(runStatus, Boolean(selected));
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

  /* W2.5: the meta line — the mock's single quiet line under the name. Two
     things used to be separate pills (the KB/child-flow subtitle, the tag
     strip); now they're one line, joined ' · ', in the same 11px meta style —
     "the meta slot is a convergence, not a conflict" (subproject plan). The
     danger tone belongs to the whole line when the subtitle carries it (a
     dangling child-flow reference), never to an individual tag. */
  const infoParts = [
    ...(subtitle ? [subtitle.text] : []),
    ...shown,
    ...(overflow.length > 0 ? [`+${overflow.length}`] : []),
  ];
  const infoLine = infoParts.length > 0 ? infoParts.join(' · ') : null;
  const infoTitle =
    overflow.length > 0
      ? [...(subtitle ? [subtitle.text] : []), ...shown, ...overflow].join(' · ')
      : infoLine;
  const infoDanger = subtitle?.tone === 'danger';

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
  // W2.6: the trailing `+` only reads as unambiguous "and then…" on a true
  // dead end. `appendAfter` (what it calls) always *adds* an edge from
  // `main`, never reroutes an existing one — so once this step already has
  // somewhere to go, the trailing `+` and the mid-edge insert `+` on that
  // same connection would sit on top of each other implying the same
  // "continue the chain" action while actually doing two different things
  // (fan out a second branch vs. splice into the one that exists). Matches
  // the mock's own model, where the terminal `+` only ever appears on its
  // one true dead-end step.
  const mainConnections = useNodeConnections({ id: instance.id, handleType: 'source', handleId: 'out-main' });
  const isDeadEnd = mainConnections.length === 0;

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
          background: tileWash(tile.ink),
          /* Also what idle's `border-current`/`currentColor` ring resolve
             against — see `STATE_CLASS`'s comment. */
          color: tile.ink,
        }}
      >
        <NodeIcon type={instance.type} manifest={manifest} size={ICON_SIZE} />

        {/* -- badges: one per corner, ever (see header) -------------------- */}
        {pinned && (
          <Badge
            placement="-left-[9px] -top-[9px] h-[22px] w-[22px] rounded-sm"
            title="Test runs reuse this step’s pinned output"
            ariaLabel="Pinned"
            role="img"
            className="border-page bg-surface text-ink-3"
          >
            <Pin size={11} strokeWidth={2} aria-hidden />
          </Badge>
        )}
        {runStatus === 'running' && <StatusDot color="var(--brand)" label="Running" pulse />}
        {runStatus === 'succeeded' && <StatusDot color="var(--good)" label="Succeeded" />}
        {runStatus === 'failed' && <StatusDot color="var(--danger)" label="Failed" />}
        {/* W2.6: the mock's fourth dot state — idle nodes read as "ready",
            not blank. W2.5 shipped without this on purpose (the plan's
            accessibility section only committed to Running/Succeeded/Failed
            continuing to announce); the mock comparison in this batch made
            "no dot at all before a run" one of the differences worth
            closing. */}
        {runStatus === 'idle' && <StatusDot color="var(--line-2)" label="Ready" />}
        {lintMessage && (
          <Badge
            placement="right-[4px] bottom-[4px] h-[14px] w-[14px]"
            role="alert"
            ariaLabel={lintMessage}
            tooltip={lintMessage}
            chrome={false}
            className="text-warn"
          >
            <TriangleAlert size={14} strokeWidth={2.2} aria-hidden />
          </Badge>
        )}
        {/* W4: the note affordance the header long reserved this corner for. */}
        {instance.note && (
          <Badge
            placement="-left-[9px] -bottom-[7px] h-[19px] w-[19px] rounded-full"
            title={instance.note}
            ariaLabel={`Note: ${instance.note}`}
            role="img"
            className="border-page bg-surface text-ink-3"
          >
            <StickyNote size={11} strokeWidth={2} aria-hidden />
          </Badge>
        )}
      </div>

      {/* The trailing `+`: add the next step from the step it follows.
          T4.3 made adding `+`-driven, but every `+` was a *global* one — the
          floating Add step, ⌘K, an edge's insert — and the anchor was
          whatever happened to be selected. On a canvas with a branch that is
          a guess. Here the anchor is the tile you pressed, so "and then…" is
          one gesture from the step you are reading. Gated to `isDeadEnd`
          (see above) — this is the mock's actual "terminal +", not a
          generalised one, once W2.6 gave it an always-on treatment that a
          "works on any step" reading collided with the mid-edge insert `+`
          the moment a step already had somewhere to go.

          W2.6 (D6): dashed, brand-tinted and breathing, always visible on a
          dead end — reversing W2.5's call to keep it hover/selection-
          revealed and static. That call was chrome-diet caution about
          animating at rest; the user has since asked for the mock's
          treatment back explicitly, so this is no longer a judgement call.
          Size stays the W2.5 deviation (28px / 44px on coarse pointers, not
          the mock's literal 22px) — under the touch floor is still under the
          touch floor regardless of what asked for the pixel back. Counter-
          scaled like every other canvas control (F1). */}
      {onAddAfter && hasMainOut && isDeadEnd && !collapsed && (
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
            'border-[1.5px] border-dashed border-[color-mix(in_srgb,var(--brand)_45%,transparent)]',
            'bg-surface text-brand shadow-[0_3px_8px_-4px_rgba(var(--brand-rgb),.5)]',
            'hover:bg-hover',
            'pointer-coarse:size-11',
            'tamtree-breathing tamtree-terminal-ring',
          )}
        >
          <span className="text-base leading-none">+</span>
        </button>
      )}

      {/* -- the name, as plain text below the tile ------------------------ */}
      <div
        className="pointer-events-none absolute left-1/2 z-[3] flex -translate-x-1/2 flex-col items-center gap-[2px]"
        style={{ top: TILE_SIZE + 10 }}
      >
        {/* W2.5: plain text, no pill — "Workflow Canvas 03"'s name treatment
            taken literally (no background, no border). The trigger-health
            dot used to live inside the pill next to the name; it still sits
            right after it, just without the pill around either. */}
        <span className="flex max-w-[150px] items-center gap-1">
          <span
            title={tooltip}
            className={cn(
              'text-sm font-bold leading-none tracking-[-0.01em] text-ink',
              collapsed ? '' : 'truncate',
            )}
          >
            {/* Zoomed out, the name is unreadable — so it says one letter and
                the tiles carry the shape of the workflow on their own. */}
            {collapsed ? label.charAt(0) : label}
          </span>
          {badge && !collapsed && (
            <span
              role="status"
              aria-label={`Trigger: ${badge.label}`}
              title={badge.tooltip}
              className={cn('h-2 w-2 shrink-0 rounded-full', TONE_DOT[badge.tone])}
            />
          )}
        </span>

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

        {/* W2.5: the meta slot. One line, chosen by precedence — (1) running
            → the W2 ticking elapsed, mono + brand-ink; (2) otherwise → the W1
            last-run telemetry — plus at most one more line underneath it: (3)
            the subtitle and tags, joined ' · '. A convergence, not a
            conflict: this is exactly the line the mock already draws under
            every node's name. */}
        {elapsed && !collapsed && (
          <span
            role="status"
            aria-label={`Running for ${elapsed}`}
            className="max-w-[150px] truncate text-xs font-semibold tabular-nums"
            style={{ fontFamily: 'var(--font-mono)', color: 'var(--brand-ink)' }}
          >
            {elapsed}
          </span>
        )}

        {/* W1: this step's last finished-run telemetry — "ran 2m ago · 180ms ·
            $0.002". History only: suppressed while this session's own run is
            actively running this node (the running elapsed above owns the
            slot then), and returns the moment it stops. Selection-driven
            first, same `opacity-100`/`group-hover` split as the trailing `+`
            — a tablet's tap selects; a mouse can also just hover. */}
        {!elapsed && data.lastRun && !collapsed && runStatus !== 'running' && (
          <span
            role="status"
            title={data.lastRun.label}
            className={cn(
              'max-w-[150px] truncate text-xs font-semibold tabular-nums',
              'transition-opacity duration-short ease-standard',
              data.lastRun.tone === 'danger' ? 'text-danger-ink' : 'text-ink-3',
              selected ? 'opacity-100' : 'opacity-0 group-hover:opacity-100',
            )}
          >
            {data.lastRun.label}
          </span>
        )}

        {/* The KB a knowledge step is bound to, the flow a child-flow step
            runs, and the derived tags — one quieter line, folded together
            rather than a stack of separate chips. Which base this step reads
            or writes, or which child it runs, is not derivable from anything
            else on screen. A dangling child reference is the one state that
            speaks up in danger tone; it will not resolve itself. */}
        {infoLine && !collapsed && (
          <span
            title={infoTitle ?? infoLine}
            className={cn(
              'max-w-[150px] truncate text-xs font-medium',
              infoDanger ? 'text-danger-ink' : 'text-ink-3',
            )}
          >
            {infoLine}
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
          /* W2.6: was `dataOut.length > 1` — a gate's `approved`/`rejected`
             rendered here *and* as the mid-edge chip (`DataEdge.tsx`,
             `edgePortLabel`), doubled up right next to the tile. The
             mid-edge chip already carries the same text, so this one goes;
             the user's instruction was explicit: "remove the ones near the
             node, keep the newly added ones." */
          labeled={false}
          ink={tile.ink}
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
