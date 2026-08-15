/**
 * ReadthroughStrip — the bottom-anchored capability tile row itself, shared by
 * the crew lead's strip (`AgentReadthrough`) and a selected member's
 * (`MemberReadthrough`, Task 3.3). Presentation only: it takes derived tiles and
 * reports activation; the two callers own their data wiring.
 *
 * A tile with an `href` renders as a real link, so ⌘/middle/shift-click still
 * open the agent page while an unmodified click configures in place (Task 3.2).
 * A tile with no `href` — a member facet that exists only inside this crew —
 * renders as a button, because there is no page to fall back to and a link to
 * nowhere would be a worse affordance than none.
 *
 * A tile whose facet has nothing attached (`empty`) collapses to a small
 * icon-only "add" chip instead of a full label+detail card, grouped after a
 * divider (`mock/agent-rail-footer` option 1a). This is the fix for the WRAP
 * risk below, not just a cosmetic change: an agent with several unconfigured
 * facets used to pay full tile width for each one, which is exactly what
 * pushed rows below the fold. Every facet still reads via its title/aria-label,
 * collapsed or not — nothing here goes screen-reader-only.
 *
 * ⚠️ This strip is bottom-anchored inside the canvas column and its tiles WRAP.
 * The batch-4 escape was three facets pushed below the viewport by a grid row
 * that sized to its tallest column; `e2e/member-capabilities.spec.ts` asserts
 * every tile is fully in view. Adding tiles here means re-checking that on a
 * short viewport.
 *
 * It also has to stay clear of `CanvasFurniture`'s zoom/minimap cluster,
 * bottom-right — `StripShell`'s `rightInset` prop mirrors the exact value
 * `CanvasFurniture` reads for its own inset, so the two slide left together
 * once the inspector panel docks instead of the (centred) strip drifting
 * into the (now-shifted) furniture.
 */

import { Link } from 'react-router';

import { opensInCanvas } from './agent-config-drawer';
import { FLOAT_BOTTOM_CLASS, FLOAT_INSET_PX } from './inspector-layout';
import type { ReadthroughTile } from './readthrough-facets';
import { tileWash } from './tiles';

const TILE_CLASS =
  'flex items-center gap-2 rounded-md px-2.5 py-1.5 text-left hover:bg-neutral-soft';

const EMPTY_CHIP_CLASS =
  'readthrough-empty-chip grid h-9 w-9 shrink-0 place-items-center rounded-md text-ink-3 transition-colors';

/** The accessible name for a tile — the badge is part of it, not decoration:
 *  "the crew set this, not the agent" is exactly what a screen-reader user
 *  needs too, whether the tile is rendered full or collapsed. */
function tileLabel(tile: ReadthroughTile): string {
  return `${tile.label}: ${tile.detail}${tile.badge ? ` (${tile.badge})` : ''}`;
}

/** The tools tile is the one facet whose detail can itself carry a warning —
 *  "N · approval" (`toolsDetail`, readthrough-facets.ts). Read off the
 *  phrasing rather than growing the pure tile contract for one dot: the copy
 *  and the dot can never disagree because there is only one source. */
function needsApproval(tile: ReadthroughTile): boolean {
  return tile.kind === 'tools' && !tile.empty && tile.detail.includes('approval');
}

/** Shared link-or-button activation behaviour (Task 3.2/3.3), parameterized so
 *  both the full tile and the collapsed chip can use it without drifting. */
function TileFrame<T extends ReadthroughTile>({
  tile,
  onActivate,
  className,
  children,
}: {
  tile: T;
  onActivate?: (tile: T) => void;
  className: string;
  children: React.ReactNode;
}) {
  const label = tileLabel(tile);
  if (tile.href === null) {
    return (
      <button
        type="button"
        title={label}
        aria-label={label}
        className={className}
        onClick={() => onActivate?.(tile)}
      >
        {children}
      </button>
    );
  }
  return (
    <Link
      to={tile.href}
      onClick={(event) => {
        // Default click configures in place (Task 3.2); ⌘/middle/shift-click
        // still open the agent page, so the tiles stay real links.
        if (!onActivate || !opensInCanvas(event)) return;
        event.preventDefault();
        onActivate(tile);
      }}
      title={label}
      aria-label={label}
      className={className}
    >
      {children}
    </Link>
  );
}

/** The icon well behind a configured tile — its background and glyph colour
 *  both come from `tile.ink` via `tileWash()` (`tiles.ts`), the same
 *  construction rule the canvas's own category tiles use: derives correctly
 *  in dark mode for free instead of needing a second `-soft` token per
 *  facet. */
function TileIcon({ tile }: { tile: ReadthroughTile }) {
  const Icon = tile.glyph;
  return (
    <span
      aria-hidden
      className="relative flex h-[26px] w-[26px] shrink-0 items-center justify-center rounded-sm"
      style={{ background: tileWash(tile.ink), color: tile.ink }}
    >
      <Icon size={14} strokeWidth={2.25} />
      {needsApproval(tile) && (
        <span className="absolute -right-1 -top-1 h-2 w-2 rounded-full border border-surface bg-warn-ink" />
      )}
    </span>
  );
}

/** An optimum width for the tile's detail line: long enough that every stock
 *  phrase ("3 knowledge bases", "This chat only") fits without clipping,
 *  short enough that a free-text value with no natural ceiling — a model
 *  profile name, a persona name — ellipsizes instead of stretching the whole
 *  strip. (Not `DETAIL_*`: that prefix is reserved for the detail-page frame
 *  constants `page-conformance.test.ts`'s `private-frame` rule guards —
 *  this is unrelated and would otherwise false-positive it.) */
const TILE_DETAIL_MAX_WIDTH = 'max-w-[18ch]';

function TileBody({ tile }: { tile: ReadthroughTile }) {
  return (
    <>
      <TileIcon tile={tile} />
      <span className="min-w-0 leading-tight">
        <span className="flex items-center gap-1.5 text-xs font-[650] text-ink">
          {tile.label}
          {tile.badge && (
            <span className="rounded-full bg-neutral-soft px-1.5 py-px text-xs font-semibold text-ink-2">
              {tile.badge}
            </span>
          )}
        </span>
        <span className={`block truncate text-xs text-ink-3 ${TILE_DETAIL_MAX_WIDTH}`}>
          {tile.detail}
        </span>
      </span>
    </>
  );
}

function TileCard<T extends ReadthroughTile>({
  tile,
  onActivate,
}: {
  tile: T;
  onActivate?: (tile: T) => void;
}) {
  return (
    <TileFrame tile={tile} onActivate={onActivate} className={TILE_CLASS}>
      <TileBody tile={tile} />
    </TileFrame>
  );
}

/** An unconfigured facet, collapsed to its icon alone — the "add X" affordance
 *  from `mock/agent-rail-footer` option 1a. Same activation as a full tile
 *  (`TileFrame`); only the visible content shrinks, never the accessible name. */
function EmptyTileChip<T extends ReadthroughTile>({
  tile,
  onActivate,
}: {
  tile: T;
  onActivate?: (tile: T) => void;
}) {
  const Icon = tile.glyph;
  return (
    <TileFrame tile={tile} onActivate={onActivate} className={EMPTY_CHIP_CLASS}>
      <Icon size={16} strokeWidth={2} />
    </TileFrame>
  );
}

/** The strip's fixed position over the canvas — shared so the two strips can
 *  never drift apart, and so only one of them is ever anchored there.
 *
 * Centred in whatever room is actually left between the canvas toolbar
 * cluster (bottom-left, Add step/Undo/Redo/Move-into-loop) and
 * `CanvasFurniture`'s zoom/minimap cluster (bottom-right) — not the full
 * canvas width. `left`/`right` are both inline (not `inset-x-0`), each
 * reserving its neighbour's actual on-screen footprint (`FlowCanvas.tsx`
 * computes both from the same fixed-width constants that neighbour renders
 * at); centring inside that narrowed box is what makes the two gaps equal by
 * construction, and what makes both the toolbar cluster's move (top ↔
 * bottom-left) and the inspector panel docking track correctly — the panel
 * closed, chrome-at-top case is just both insets at their plain few-px
 * defaults. Lower z-index than either neighbour (`z-[5]` vs their `z-10`):
 * they are the more important controls, so on any residual crowding they win
 * hit-testing, not the strip. */
function StripShell({
  children,
  leftInset = '0px',
  rightInset = `${FLOAT_INSET_PX}px`,
}: {
  children: React.ReactNode;
  leftInset?: string;
  rightInset?: string;
}) {
  return (
    <div
      className={`pointer-events-none absolute z-[5] flex justify-center px-3 transition-[left,right] duration-short ease-standard ${FLOAT_BOTTOM_CLASS}`}
      style={{ left: leftInset, right: rightInset }}
    >
      {children}
    </div>
  );
}

export interface ReadthroughPositionProps {
  /** How far the canvas toolbar cluster reaches in from the left — pass a
   *  value that already accounts for its full rendered width (and a gap), not
   *  just its own inset, so the strip centres in the space actually left over.
   *  Defaults to no reservation (toolbar is elsewhere — e.g. docked at top). */
  leftInset?: string;
  /** How far `CanvasFurniture`'s zoom/minimap cluster reaches in from the
   *  right, its own inset plus its full rendered width and a gap — mirrors
   *  `leftInset`. Defaults to the plain floating-chrome inset (panel closed,
   *  furniture width unreserved — only correct as a fallback, real callers
   *  should always pass the computed value). */
  rightInset?: string;
}

/** The one-line message shown in place of tiles (no lead chosen yet, a bare
 *  member) — same anchoring, so the canvas does not shift when it becomes a
 *  strip. */
export function ReadthroughNotice({
  children,
  leftInset,
  rightInset,
}: { children: React.ReactNode } & ReadthroughPositionProps) {
  return (
    <StripShell leftInset={leftInset} rightInset={rightInset}>
      <div className="rounded-md border border-dashed border-line-2 bg-surface/95 px-3 py-2 text-xs text-ink-3 backdrop-blur">
        {children}
      </div>
    </StripShell>
  );
}

export function ReadthroughStrip<T extends ReadthroughTile>({
  tiles,
  onActivate,
  leftInset,
  rightInset,
}: {
  tiles: readonly T[];
  /** Configure this facet without leaving the canvas (DoD-3). Omitted leaves
   *  linked tiles as plain navigation. */
  onActivate?: (tile: T) => void;
} & ReadthroughPositionProps) {
  // Configured facets keep their full label+detail card; empty ones collapse
  // to an icon-only chip grouped after a divider (option 1a) — see the module
  // note for why this isn't just cosmetic.
  const full = tiles.filter((tile) => !tile.empty);
  const collapsed = tiles.filter((tile) => tile.empty);
  return (
    <StripShell leftInset={leftInset} rightInset={rightInset}>
      <div className="pointer-events-auto flex max-w-full flex-wrap items-center justify-center gap-1.5 rounded-md border border-line bg-surface/90 p-1.5 backdrop-blur">
        {full.map((tile) => (
          <TileCard key={tile.kind} tile={tile} onActivate={onActivate} />
        ))}
        {collapsed.length > 0 && (
          <>
            {full.length > 0 && <span className="mx-0.5 h-6 w-px shrink-0 bg-line" aria-hidden />}
            {collapsed.map((tile) => (
              <EmptyTileChip key={tile.kind} tile={tile} onActivate={onActivate} />
            ))}
          </>
        )}
      </div>
    </StripShell>
  );
}
