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
 *     top-right     run status — a 19px disc carrying the outcome as a glyph
 *                   (spinner · ✓ · ! · –), or the quiet 13px "ready" dot
 *                   before a run. E1: colour is never the only signal.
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
 *     running > errored > selected > succeeded > queued > skipped > hover > idle
 *
 * A step that failed while selected reads as failed. Selection is recoverable
 * information (you clicked it, you know); a failure is not. `queued` and
 * `skipped` (E1) sit *below* selection for the mirror-image reason: they are
 * the states you click a tile to ask about, so the ring has to survive them.
 * Lint is not a tile state — the TriangleAlert glyph carries it, and the border
 * stays the category ink (idle) or the run outcome (green / red). Painting lint
 * as a whole-tile `--warn` border made a flagged agent look like a different
 * kind of step.
 *
 * The state comes from `data.runState` — `run-graph.ts`'s whole-graph verdict,
 * not this step's own wire status, because `skipped` is a statement no single
 * step can make about itself. `data.runStatus` is still the wire's word and
 * still owns the live-only chrome (the elapsed ticker, the failure text).
 *
 * B1's `data.proposed` is the one thing that can pre-empt the list, and only in
 * its `added` form — a ghost tile has no run and no selection to compete with.
 * Its other three values are an outline and a tag laid *over* whatever the
 * precedence above decided, because a step the Composer wants to edit is still
 * a step that succeeded, failed, or is the one you have selected.
 *
 * ## Ports
 *
 * Unchanged in behaviour from the card: data ports (`main`/`error`) enter left
 * and leave right, `ai_*` cluster ports enter at the bottom and leave from the
 * top, accents from `PORT_COLORS`. Only the box they are anchored to changed.
 */

import {
  Handle,
  Position,
  useConnection,
  useNodeConnections,
  useStore,
  type NodeProps,
} from '@xyflow/react';
import { useQuery } from '@tanstack/react-query';
import { Pencil, Pin, StickyNote, TriangleAlert } from 'lucide-react';
import { memo, useEffect, useState, type ReactNode } from 'react';
import { Link } from 'react-router';

import { Input } from '../components/ui';
import { listFlows } from '../lib/flows';
import { listKnowledgeBases } from '../lib/knowledge';
import { cn } from '../lib/utils';
import { useCanvasActions, useCanvasTool } from './canvas-actions';
import { canvasTapProps, counterScaleStyle, useCanvasCounterScale } from './canvas-touch';
import type { CanvasNode, TamtreeNodeData } from './convert';
import { isKnowledgeBound, knowledgeSubtitle } from './knowledge-nodes';
import { formatStepDuration } from './last-run';
import { isChildFlowStep, subflowSubtitle, type SubflowSummary } from './subflow-nodes';
import { NodeIcon } from './node-icons';
import { DATA_PORT_TYPES, PORT_COLORS } from './ports';
import { tileFromStatus, type TileRunState } from './run-graph';
import { splitTags, tileTags } from './tile-tags';
import { NODE_NAME_CLASS, NodeLabelStack, NodeMetaLine } from './node-label';
import { LABEL_COLLAPSE_ZOOM, TILE_RADIUS, TILE_SIZE, tileFor, tileWash } from './tiles';
import { TONE_DOT, healthBadge } from './trigger-health';
import type { PortSpec } from './types';

/** The icon:tile ratio. W2.5: 26 on 60 (was 44 on 72) — the mock's own value.
 *  The ratio drops from 61% to 43%, which is what gives the mock's tile its
 *  airy, less-cramped feel next to the old icon-filled square. */
const ICON_SIZE = 26;

type TileState =
  | 'running'
  /** D4: an approval gate is parked here. Warn-toned and still, not running:
   *  a spinner on a step that has stopped and is waiting for a person is the
   *  one claim a run surface must not make. */
  | 'waiting'
  | 'errored'
  | 'selected'
  | 'succeeded'
  /** E1: the run is coming here but hasn't arrived. */
  | 'queued'
  /** E1: a branch decision means it never will. */
  | 'skipped'
  /** B1: a step the composer proposes adding. Not a run state and not in the
   *  precedence list below — a ghost has no run to report and cannot be
   *  selected, so it is the whole of what this tile is. */
  | 'proposed'
  | 'idle';

/** The single active state, in precedence order (see the header). `hover` is
 *  left to CSS — it is the one state that doesn't need to beat anything.
 *  Lint is not in this list: it never owns the border.
 *
 *  E1 adds `queued` and `skipped` *below* selection, where the outcome states
 *  sit above it: an outcome is a fact worth interrupting a selection to show,
 *  whereas "hasn't run" and "won't run" are exactly the states you select a
 *  tile to ask about, so the selection ring has to survive them. */
function tileState(
  runState: TileRunState,
  selected: boolean,
  proposed: TamtreeNodeData['proposed'],
): TileState {
  /* B1: a ghost is drawn from the proposal, not from the document — there is
     no run row behind it and React Flow never lets it be selected, so nothing
     below can apply. The *other* proposal marks (`edited`, `removed`,
     `applied`) are deliberately **not** here: they sit on a tile that has a
     real run state and a real selection, and swallowing either would mean
     clicking a change row lit a tile that then refused to show it was
     selected. They are an outline and a tag over whatever this says. */
  if (proposed === 'added') return 'proposed';
  if (runState === 'running') return 'running';
  /* Above selection, with the other outcomes: "this is why the run stopped"
     is a fact worth interrupting a selection to show. */
  if (runState === 'waiting') return 'waiting';
  if (runState === 'failed') return 'errored';
  if (selected) return 'selected';
  if (runState === 'succeeded') return 'succeeded';
  if (runState === 'queued') return 'queued';
  if (runState === 'skipped') return 'skipped';
  return 'idle';
}

/** Border and shadow per state. **Every state is a 1px hairline** — the
 *  prototype's own geometry (`.box` in `tamtreecanvas.html`: `border:1px solid
 *  rgba(96,44,186,.3)` at rest, nothing heavier in any state). This replaced
 *  the earlier vocabulary — 2px full-ink idle borders, 3px outcome borders and
 *  a 4px halo on every tile — after review against the prototype: at 60px the
 *  tile is small enough that a 2px edge at full saturation is a third of the
 *  glyph's own stroke weight, so the border competed with the drawing instead
 *  of framing it, and rings on every tile turned a run into a wall of haloes.
 *  Widths never move the box regardless: `box-sizing: border-box` keeps the
 *  60×60 constant, so the only thing at stake here is weight.
 *
 *  Two rules carry the whole set:
 *
 *  - **Colour, not thickness, tells the states apart.** Idle is the tile's own
 *    ink at 30% (`currentColor`, resolving against the `color: tile.ink` set
 *    below — a static Tailwind class rather than a per-render inline string);
 *    outcomes take `--good`/`--danger`/`--running` at the prototype's alphas.
 *  - **Only a state that is *about* this instant rings.** Done gets a 2px
 *    ring at 20%, errored a 3px one (`--danger-ring`), selected a 3px brand
 *    one plus the lift; idle, queued and skipped carry no ring at all, which
 *    is what lets the three that do read as emphasis.
 *
 *  Ring colours are `color-mix(… %, transparent)` off the saturated source
 *  token — **not** the `-soft` tokens, which are pre-mixed near-white pastels
 *  (`--good-soft` renders barely distinguishable from `--canvas-bg`) meant for
 *  opaque fills like the failure-text badge below. Mixing against a saturated
 *  source is what keeps a low-alpha ring visible on the near-white canvas; do
 *  not swap back to a `-soft` token here. */
/*  D2 (answered 2026-08-17), and the reason this map changed: brand orange
 *  used to mean *running* and *selected* at once, so the one moment you most
 *  need to tell them apart — clicking the step that is running — was the one
 *  moment the tile could not. Running now takes `--running` (the same blue
 *  `RunChip` already uses for it, so the two surfaces agree), and selection
 *  keeps brand. Brand is the app's action colour and selection is the closest
 *  thing on a canvas to an action; a status has no business borrowing it. */
const STATE_CLASS: Record<TileState, string> = {
  /* The halo (`tamtree-tile-running`) is applied at the call site, not here —
     it is conditional on the stream still being live (A7). */
  running: 'border border-running',
  /* Solid, not dashed, and no halo: something *is* here, it is simply not
     moving. The ring is warn's, at succeeded's weight, so a parked gate reads
     as a state of its own beside a finished step rather than as a variant of
     running. */
  waiting:
    'border border-warn shadow-[0_0_0_3px_color-mix(in_srgb,var(--warn)_22%,transparent)]',
  errored: 'border border-danger shadow-[0_0_0_3px_var(--danger-ring)]',
  selected:
    'border border-brand -translate-y-0.5 shadow-[0_0_0_3px_rgba(var(--brand-rgb),.26),0_8px_18px_-10px_rgba(17,24,39,.22)]',
  succeeded:
    'border [border-color:color-mix(in_srgb,var(--good)_55%,transparent)] shadow-[0_0_0_2px_color-mix(in_srgb,var(--good)_20%,transparent)]',
  /* E1: both are *absences*, and both say so by going dashed and quiet rather
     than by taking a colour — a colour would claim something happened here.
     Queued keeps the tile's own ink (it is still going to run, and which step
     it is still matters); skipped drops further and loses the ring entirely,
     because the branch not taken is the single most common thing a person
     misreads on a canvas and it needs to recede, not compete. */
  queued: 'border border-dashed border-current opacity-[.55]',
  skipped: 'border border-dashed border-line-2 opacity-[.42]',
  /* B1: compose violet, dashed, and lighter than anything real. Violet because
     the Composer is the only thing on this canvas that speaks in it, and a
     proposal is the one thing here that is not yours yet. It used to be
     `brand` — the hue the selection and the running step already own — which
     left a ghost distinguishable from your own state by dash pattern alone.
     Dashed for the same reason E1's absences are (this step is not there yet)
     and translucent so a ghost never reads as a step someone forgot to
     configure. No ring: idle's halo is what makes a real tile sit on the
     canvas, and a ghost is supposed to hover above it. */
  proposed: 'border-[1.5px] border-dashed border-compose opacity-[.62]',
  /* No resting shadow: the prototype's tiles sit flat on the canvas and are
     lifted only by the pointer, which is what makes the hover read as an
     affordance rather than as decoration every tile already wears. */
  idle:
    'border [border-color:color-mix(in_srgb,currentColor_30%,transparent)] hover:-translate-y-0.5 hover:shadow-[0_8px_18px_-10px_rgba(17,24,39,.26)]',
};

/** B1's *additive* marks, for the three states that sit on a tile that is
 *  really there. An `outline` rather than a border: the border is spoken for by
 *  the run outcome and the selection ring, and this has to be readable over
 *  both. It follows the tile's `borderRadius`, so it reads as a second edge of
 *  the same shape rather than a box drawn around it. */
const PROPOSAL_OUTLINE: Record<'edited' | 'removed' | 'applied', string> = {
  edited: 'outline-2 outline-dashed outline-compose outline-offset-4',
  removed: 'outline-2 outline-dashed outline-danger outline-offset-4',
  /* Solid and green: this one is not a proposal any more, it is the proof that
     what you approved is what landed. */
  applied: 'outline-2 outline-good outline-offset-4',
};

/** The tag above the tile. Four words for four states, all of them sparkled —
 *  the Composer's own mark, so "this is not something you did" needs no
 *  explaining. */
const PROPOSAL_TAG: Record<NonNullable<TamtreeNodeData['proposed']>, { text: string; className: string }> = {
  added: { text: '✦ Proposed', className: 'bg-compose-soft text-compose-ink' },
  edited: { text: '✦ Edits', className: 'bg-compose-soft text-compose-ink' },
  removed: { text: '✦ Removing', className: 'bg-danger-soft text-danger-ink' },
  applied: { text: '✦ Added', className: 'bg-good-soft text-good-ink' },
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
  /* A boolean selector, not the whole connection object: this subscribes every
     port on the canvas, and anything finer-grained would re-render all of them
     on every pointer move of a drag. */
  const connecting = useConnection((c) => c.inProgress);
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
  /* Flush, not standing off. The port used to sit 10.5px clear of the tile on
     an earlier mock's advice, which put a visible dot in the gap and started
     every connection from *it* rather than from the step: a tile, a floating
     circle, and then a line. `tamtreecanvas.html` draws no port at all and
     every path leaves the tile's own edge (`M112,242` against a tile whose
     right edge is x=112), so the dot's centre moves onto the border — half its
     11px on each side — and the edge it anchors now touches the step.
     Left/right only; the `ai_*` cluster ports (top/bottom) are not part of the
     prototype's model and keep React Flow's default placement. */
  const standoff =
    position === Position.Left
      ? { left: -5.5 }
      : position === Position.Right
        ? { right: -5.5 }
        : {};

  return (
    <>
      <Handle
        id={`${direction}-${port.name}`}
        type={direction === 'in' ? 'target' : 'source'}
        position={position}
        title={`${port.name} (${port.type})`}
        /* Invisible until wanted — see `tamtree-port` in `tokens.css`. The
           prototype has no ports on its canvas, but it is a drawing and this
           is a graph you build: something has to be draggable, so the dot
           resolves on hovering the step and while a connection is in flight,
           and is not there the rest of the time.

           `connecting` is the second half of that: React Flow's own
           `connectionindicator` marks *valid ends* mid-drag, but at rest it
           marks every startable handle too, so it cannot tell the two apart
           on its own. Pairing it with the store's `inProgress` is what lets
           the whole canvas show you where a dragged connection can land
           without lighting every port on the canvas the rest of the time. */
        className={cn('tamtree-port', connecting && 'tamtree-port-connecting')}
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
 *  the native `title` (their label is one word: Ready / Done / Failed);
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

/**
 * The run-status corner badge.
 *
 * History worth keeping, because this has now moved twice. It began as a 19px
 * icon-in-circle; W2.5 shrank it to a 13px colour-only dot, on the grounds that
 * the *lucide* icon inside it did not survive the tile shrinking from 72px to
 * 60px. E1 restores a glyph, because colour alone is the whole problem: a
 * running tile, a succeeded tile and a failed tile were told apart by hue and
 * nothing else, which fails anyone who cannot separate those hues and fails
 * everyone at the zoom where a tile is 30px and its border is one pixel.
 *
 * What makes it work this time is that the glyph is *text* — `✓` at `text-xs`,
 * extrabold, white on a filled disc — not a stroked icon at that size, which is
 * what actually stopped reading. The prototype draws the same badge at the same
 * proportion (21px on its ~68px tile; 19 on 60 here), so this is a return to a
 * size that has been looked at, not a revert. Its 11px type becomes `text-xs`:
 * D7's scale is six steps and only six, and `page-conformance` enforces it.
 *
 * `role="status"` and the label are unchanged: `Running` / `Done` /
 * `Failed` / `Skipped` still announce, and now the glyph says the same thing
 * to the eye.
 */
function StatusBadge({
  color,
  label,
  glyph,
  pulse = false,
}: {
  color: string;
  label: string;
  glyph?: ReactNode;
  pulse?: boolean;
}) {
  /* No glyph — `idle`'s "Ready" — stays the quiet 13px dot it has been. There
     is no outcome to spell out, and a badge that shouts "nothing has happened"
     on every tile of an unrun flow is the loudest thing on the canvas. */
  const bare = glyph === undefined;
  return (
    <span
      role="status"
      aria-label={label}
      title={label}
      className={cn(
        'absolute z-[2] grid place-items-center rounded-full border-page',
        bare
          ? '-right-[4px] -top-[4px] h-[13px] w-[13px] border-[2.5px]'
          : '-right-[6px] -top-[6px] h-[19px] w-[19px] border-2 text-xs font-extrabold leading-none text-white',
        pulse && 'tamtree-status-pulse',
      )}
      style={{ background: color, boxShadow: `0 0 0 2px color-mix(in srgb, ${color} 22%, transparent)` }}
    >
      {glyph}
    </span>
  );
}

/** The badge's spinner. Two turning arcs would be a lucide icon at 9px; this is
 *  a bordered circle with one contrasting edge, which is legible at any size
 *  because it is a shape rather than a drawing. */
function BadgeSpinner() {
  return (
    <span
      aria-hidden
      className="tamtree-badge-spin block h-[9px] w-[9px] rounded-full border-2 border-white/45 border-t-white"
    />
  );
}

/** The corner badge for a tile's run state, or nothing. `queued` deliberately
 *  has none — see the call site. */
function badgeFor(runState: TileRunState): ReactNode {
  switch (runState) {
    case 'running':
      return <StatusBadge color="var(--running)" label="Running" glyph={<BadgeSpinner />} pulse />;
    /* No spinner and no pulse — the two things that say "working". A pause
       glyph, because that is what a gate does to a run. */
    case 'waiting':
      return <StatusBadge color="var(--warn)" label="Waiting for you" glyph="⏸" />;
    case 'succeeded':
      return <StatusBadge color="var(--good)" label="Done" glyph="✓" />;
    case 'failed':
      return <StatusBadge color="var(--danger)" label="Failed" glyph="!" />;
    /* An en dash, not a hyphen: at this size a hyphen is three pixels and reads
       as a speck of dirt on the badge. */
    case 'skipped':
      return <StatusBadge color="var(--ink-3)" label="Skipped — the run went another way" glyph="–" />;
    case 'idle':
      return <StatusBadge color="var(--line-2)" label="Ready" />;
    default:
      return null;
  }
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

/**
 * The tile's name, editable in place while the canvas is in edit mode.
 *
 * A step's name **is** its id, so committing one is a refactor of the whole
 * definition — which is why this owns no rename logic at all and hands the text
 * to the canvas's one rename path. It owns exactly the editing session: the
 * draft, the refusal, and the three ways out.
 *
 * `Escape` stops here rather than travelling on. The canvas's escape chain
 * clears the selection, and cancelling a rename you started by mistake must not
 * also throw away the step you were working on — a cancel that costs more than
 * the thing it cancels is one people learn not to press.
 */
function InlineName({
  name,
  collapsedInitial,
  editable,
  tooltip,
  problemFor,
  onCommit,
}: {
  name: string;
  /** Zoomed out the tile shows one letter; there is nothing to rename there. */
  collapsedInitial: string | null;
  editable: boolean;
  tooltip?: string;
  problemFor: (next: string) => string | null;
  onCommit: (next: string) => void;
}) {
  const [draft, setDraft] = useState<string | null>(null);

  // Leaving edit mode (or a soft freeze arriving) abandons an open session
  // rather than stranding an input the mode no longer explains.
  useEffect(() => {
    if (!editable) setDraft(null);
  }, [editable]);

  /* Focus on mount, via the ref callback rather than an effect: the input only
     exists while a session is open, so "mounted" and "just started editing" are
     the same moment and there is no second signal to keep in step. Selecting
     the text too — the common rename replaces the name rather than appends. */
  const focusOnMount = (el: HTMLInputElement | null) => {
    if (!el) return;
    el.focus();
    el.select();
  };

  if (draft === null || collapsedInitial !== null) {
    return (
      <span
        title={tooltip}
        onClick={
          editable
            ? (event) => {
                // The click still selects the node underneath — this only stops
                // it reaching the pane and clearing the selection first.
                event.stopPropagation();
                setDraft(name);
              }
            : undefined
        }
        className={cn(
          NODE_NAME_CLASS,
          collapsedInitial !== null ? '' : 'truncate',
          editable &&
            'nodrag nopan pointer-events-auto cursor-text rounded-sm px-1 hover:bg-surface-2',
        )}
      >
        {collapsedInitial ?? name}
      </span>
    );
  }

  const problem = problemFor(draft);
  const commit = () => {
    if (problem) return; // stay open; the sentence below says why
    if (draft.trim() !== name) onCommit(draft);
    setDraft(null);
  };

  return (
    <span className="flex flex-col items-center gap-[2px]">
      {/* The app's field recipe, worn down to the tile's own type. The shared
          `Input`, not a bare element, so the invalid state paints the same
          danger border and glow it does in every panel — a rename refused on
          the canvas and a rename refused in the inspector are one thing. */}
      <Input
        ref={focusOnMount}
        value={draft}
        aria-label={`Rename ${name}`}
        aria-invalid={problem ? true : undefined}
        onChange={(event) => setDraft(event.target.value)}
        onClick={(event) => event.stopPropagation()}
        onBlur={commit}
        onKeyDown={(event) => {
          event.stopPropagation();
          if (event.key === 'Enter') {
            event.preventDefault();
            commit();
          } else if (event.key === 'Escape') {
            event.preventDefault();
            setDraft(null);
          }
        }}
        className={cn(
          'nodrag nopan pointer-events-auto w-[150px] px-1 py-[2px]',
          'text-center text-sm font-bold leading-none tracking-[-0.01em]',
        )}
      />
      {problem && (
        <span className="max-w-[180px] rounded-sm bg-danger-soft px-[6px] py-[2px] text-center text-xs font-medium leading-snug text-danger-ink">
          {problem}
        </span>
      )}
    </span>
  );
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
    childDirty,
    proposed,
  } = data;
  const tile = manifest ? tileFor(manifest) : tileFor({ category: '', kind: 'action' });
  /* E1: what the *graph* concluded, which is a superset of what the wire said.
     `runStatus` is still the wire's own word and still owns everything that is
     strictly about a live step — the elapsed ticker, the failure text, the link
     to the trace. `runState` owns what is drawn, because only the graph knows
     that a step with no row at all was skipped rather than simply untouched.
     Absent (a synthetic node, a test, an unmounted canvas) it falls back to the
     wire, which is exactly the old behaviour. */
  const runState: TileRunState = data.runState ?? tileFromStatus(runStatus);
  const state = tileState(runState, Boolean(selected), proposed);
  /* W2: only while this step is actually running — a step that already finished
     has no "elapsed" left to tick, whatever `startedAt` still holds. A7 adds
     the second condition: nor does one whose stream is gone. A clock counting
     up off a connection that stopped delivering is the most literal form of
     stale state shown as current — it is *generating* new numbers from old
     news. It freezes; the run chip says why. */
  const elapsed = useTickingElapsed(
    runStatus === 'running' && !data.runStale ? startedAt : null,
  );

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
  const { onAddAfter, onEditNode, onRenameNode, renameProblem } = useCanvasActions();
  const tool = useCanvasTool();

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

  /* T2.9: the visible way to expand a child flow in place. The context menu and
     the frame header's chevron do the same thing; a canvas that only reveals a
     feature to whoever guesses to double-tap has not shipped it — which is
     exactly the argument that made it safe for D6 to take the double-click away
     and give it to the panel.

     Lifted out of the JSX because it now has two homes: beside the pencil when
     there is one, and alone in the meta row when there is not. ≥44px on a
     coarse pointer, and `nodrag`/`nopan` so tapping it never starts a canvas
     gesture. */
  const expansionPill =
    expansion && !expansion.refused && !collapsed ? (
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
    ) : null;

  return (
    /* The wrapper is exactly the tile. Everything below it is absolutely
       positioned and so contributes nothing to React Flow's measured node
       size — which is what keeps edges anchored to the tile's edges and keeps
       a long name from changing where a connection lands. */
    <div
      className={cn(
        'group relative',
        /* C5: outside the scope "Run from here" would touch. A dim, not a
           state — the tile keeps whatever it is already saying about its last
           run, and this is a transient answer to "what would that button do".
           On the wrapper rather than the tile box so the label and the badges
           fade with it; a tile at 35% under a full-strength name reads as a
           rendering fault rather than an explanation. */
        data.outOfScope && 'opacity-35 transition-opacity duration-short ease-standard',
        /* B1: a step the proposal would delete. Dimmed on the wrapper, like
           the scope dim above, so its name goes with it — a full-strength
           label under a faded tile reads as a rendering fault. */
        proposed === 'removed' && 'opacity-55',
      )}
      style={{ width: TILE_SIZE, height: TILE_SIZE }}
    >
      {/* B1: what the Composer is proposing here, said in words. The outline
          alone cannot distinguish "this step changes" from "this step goes",
          and the whole point of proposing is that the user can tell. */}
      {proposed && !collapsed && (
        <span
          className={cn(
            'pointer-events-none absolute left-1/2 z-[4] -translate-x-1/2 whitespace-nowrap rounded-full px-1.5 py-px text-xs font-bold tracking-wide',
            PROPOSAL_TAG[proposed].className,
          )}
          style={{ top: -20 }}
        >
          {PROPOSAL_TAG[proposed].text}
        </span>
      )}
      {/* D7 — "there is a workflow inside me", said by the shape rather than by
          a gesture. Two dashed rounded rects standing off behind the tile, so a
          loop, a sub-workflow and a crew step read as a *container* at a glance
          and at any zoom. This is what a child-flow step gains in exchange for
          double-click, which now opens its panel like every other node's.

          All three child-flow types, not only loop: they all contain a
          workflow, and a rule that fires on one of the three reads as a bug.

          Only on a **resolved** child. A dangling reference already speaks up
          in danger tone in the meta line, and drawing a container around
          nothing would contradict it.

          Kept below the label-collapse zoom, unlike every other adornment: down
          there you are reading the *shape* of the workflow, and that is exactly
          where a loop must not look like a plain step. Pure CSS off the tile's
          own category hue, no new data, and `pointer-events-none` so it can
          never eat a click meant for the tile. */}
      {/* D2 — this step's child flow has edits that are not on the server.
          Deliberately drawn even when the frame is *collapsed*, which is the
          case it exists for: collapsing hides the edits, and without a mark
          here there is nothing anywhere on screen saying unsaved work exists.
          It sits on the layered stack's own corner rather than taking a badge
          slot, because all four of those are spoken for. */}
      {childDirty && (
        <span
          role="status"
          aria-label={`${label} has unsaved sub-workflow changes`}
          title="This sub-workflow has changes that aren’t saved yet."
          data-testid="child-dirty"
          className="pointer-events-none absolute z-[5] size-2 rounded-full bg-brand ring-2 ring-page"
          style={{ left: -11, bottom: -11 }}
        />
      )}

      {childFlow && subtitle?.tone === 'normal' && (
        <div
          aria-hidden
          data-testid="child-flow-stack"
          className="pointer-events-none absolute inset-0"
          style={{ color: tile.ink }}
        >
          {/* Each rect keeps the tile's corner curve at its own radius, so the
              stack reads as the same shape three times rather than as three
              shapes. Geometry and opacity travel together inline: they are one
              fact about how far back a layer stands. */}
          <span
            className="absolute border border-dashed border-current"
            style={{ inset: -4, borderRadius: TILE_RADIUS + 4, opacity: 0.3 }}
          />
          <span
            className="absolute border border-dashed border-current"
            style={{ inset: -8, borderRadius: TILE_RADIUS + 8, opacity: 0.15 }}
          />
        </div>
      )}
      <div
        data-state={state}
        data-proposed={proposed}
        title={tooltip}
        className={cn(
          'relative flex h-full w-full items-center justify-center border-solid',
          'transition-[transform,box-shadow,border-color,border-width] duration-short ease-standard',
          STATE_CLASS[state],
          /* A7: the halo is an assertion that something is happening *right
             now*, so it is kept out of `STATE_CLASS` and applied only while the
             stream is actually delivering. With the connection down the border
             colour stays — that is still the last thing we were told — and the
             animation stops making a claim nobody can back. */
          state === 'running' && !data.runStale && 'tamtree-tile-running',
          /* B1: additive, so the tile underneath keeps saying whatever it was
             already saying about the run and the selection. */
          proposed && proposed !== 'added' && PROPOSAL_OUTLINE[proposed],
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
        {/* E1: one badge, chosen from the *graph's* verdict rather than from
            the wire's status — which is what lets `skipped` have a badge at
            all, since nothing on the wire ever reports it. `queued` gets
            none: the dashed tile already says "not yet", and a badge on every
            step ahead of the frontier would turn a running canvas into a wall
            of markers. W2.6's "Ready" dot survives as `idle`'s. */}
        {/* B1: never on a ghost — a step that is not there yet has no run to
            report, and "Ready" on a proposal claims it is part of the flow. */}
        {proposed !== 'added' && badgeFor(runState)}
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
      {/* CF2.1: the stack's geometry moved to `node-label.tsx` when the crew
          member became a tile too. Two label stacks agreeing by coincidence is
          how B7's three-colours bug happened. */}
      <NodeLabelStack>
        {/* W2.5: plain text, no pill — "Workflow Canvas 03"'s name treatment
            taken literally (no background, no border). The trigger-health
            dot used to live inside the pill next to the name; it still sits
            right after it, just without the pill around either. */}
        <span className="flex max-w-[150px] items-center gap-1">
          {/* Zoomed out, the name is unreadable — so it says one letter and the
              tiles carry the shape of the workflow on their own. Plain text in
              hand and select mode; only edit mode makes it a field, because a
              name that turns into an input under any click would make every
              mis-aimed click on a busy canvas start a rename. */}
          <InlineName
            name={label}
            collapsedInitial={collapsed ? label.charAt(0) : null}
            editable={tool === 'edit' && Boolean(onRenameNode)}
            tooltip={tooltip}
            problemFor={(next) => renameProblem?.(instance.id, next) ?? null}
            onCommit={(next) => onRenameNode?.(instance.id, next)}
          />
          {badge && !collapsed && (
            <span
              role="status"
              aria-label={`Trigger: ${badge.label}`}
              title={badge.tooltip}
              className={cn('h-2 w-2 shrink-0 rounded-full', TONE_DOT[badge.tone])}
            />
          )}
        </span>

        {/* Why this step will not expand, in place of the pill. An affordance
            that does nothing reads as broken, so the pill is replaced rather
            than disabled. */}
        {expansion?.refused && !collapsed && (
          <span className="max-w-[150px] truncate rounded-sm bg-warn-soft px-[7px] py-[2px] text-xs font-medium text-warn-ink">
            {expansion.refused}
          </span>
        )}

        {/* Ask 5 — the way into a step's panel that does not require knowing
            about double-click. It sits in the meta row beside the Expand pill
            rather than on the tile: all four tile corners are spoken for
            (pinned TL, run status TR, note BL, lint BR) and that rule is worth
            more than this button's proximity to the icon.

            Revealed on hover or selection, the same split the last-run line
            uses two blocks down — a tablet's tap selects, a mouse can hover —
            so nothing new is being taught here. */}
        {onEditNode && !collapsed ? (
          <span className="relative flex items-center justify-center">
            {expansionPill}
            <button
              type="button"
              data-testid="node-edit"
              aria-label={`Edit ${label}`}
              title={`Edit ${label}`}
              onClick={(event) => {
                event.stopPropagation();
                onEditNode(instance.id);
              }}
              // F3: a tap never became a click inside the canvas — React Flow
              // preventDefaults the touch sequence to own panning.
              {...canvasTapProps(() => onEditNode(instance.id))}
              style={counterScaleStyle(counter, 'top center')}
              className={cn(
                'canvas-counter nodrag nopan pointer-events-auto flex items-center rounded-sm',
                'bg-surface-2 px-[7px] py-[4px] text-ink-2 hover:bg-hover hover:text-ink',
                'transition-opacity duration-short ease-standard',
                'pointer-coarse:h-11 pointer-coarse:px-3',
                /* Beside the pill, but *out of the flow* when there is one. The
                   reveal is an opacity fade, so a hidden pencil still holds its
                   width — in flow it pushed the Expand pill 15px off the tile's
                   centre on every child-flow step, measured in a browser, and a
                   pill visibly off-centre under a centred name reads as a
                   rendering fault. Hanging it off the pill's left edge leaves
                   the pill exactly where it has always been.

                   With no pill it is the row's only child and centres itself,
                   which is what a plain step wants. */
                expansionPill && 'absolute right-full mr-1',
                selected ? 'opacity-100' : 'opacity-0 group-hover:opacity-100',
              )}
            >
              <Pencil className="h-3 w-3" aria-hidden />
            </button>
          </span>
        ) : (
          expansionPill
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
          <NodeMetaLine
            title={infoTitle ?? infoLine}
            className={infoDanger ? 'text-danger-ink' : undefined}
          >
            {infoLine}
          </NodeMetaLine>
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
      </NodeLabelStack>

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
