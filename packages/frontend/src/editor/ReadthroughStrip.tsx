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
 */

import { Link } from 'react-router';

import { cn } from '../lib/utils';
import { opensInCanvas } from './agent-config-drawer';
import type { ReadthroughTile } from './readthrough-facets';
import { KIND_TILE } from './tiles';

const subTile = KIND_TILE.ai_sub;

const TILE_CLASS =
  'flex items-center gap-2 rounded-md border border-line bg-surface px-2.5 py-1.5 text-left hover:border-brand hover:shadow-pop';

const EMPTY_CHIP_CLASS =
  'grid h-9 w-9 shrink-0 place-items-center rounded-md border border-transparent text-ink-3 hover:border-line hover:bg-neutral-soft hover:text-ink-2';

/** The accessible name for a tile — the badge is part of it, not decoration:
 *  "the crew set this, not the agent" is exactly what a screen-reader user
 *  needs too, whether the tile is rendered full or collapsed. */
function tileLabel(tile: ReadthroughTile): string {
  return `${tile.label}: ${tile.detail}${tile.badge ? ` (${tile.badge})` : ''}`;
}

/** The tools tile is the one facet whose detail can itself carry a warning —
 *  "N tools · N need approval" (`toolsDetail`, readthrough-facets.ts). Read off
 *  the phrasing rather than growing the pure tile contract for one dot: the
 *  copy and the dot can never disagree because there is only one source. */
function needsApproval(tile: ReadthroughTile): boolean {
  return tile.kind === 'tools' && !tile.empty && /needs? approval/.test(tile.detail);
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

function TileIcon({ tile, className }: { tile: ReadthroughTile; className?: string }) {
  const Icon = tile.glyph;
  return (
    <span
      aria-hidden
      className={cn(
        'relative flex h-[22px] w-[22px] shrink-0 items-center justify-center rounded-sm',
        subTile.className,
        className,
      )}
    >
      <Icon size={13} strokeWidth={2.25} />
      {needsApproval(tile) && (
        <span className="absolute -right-1 -top-1 h-2 w-2 rounded-full border border-surface bg-warn-ink" />
      )}
    </span>
  );
}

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
        <span className="block truncate text-xs text-ink-3">{tile.detail}</span>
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
 *  never drift apart, and so only one of them is ever anchored there. */
function StripShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="pointer-events-none absolute inset-x-0 bottom-0 z-10 flex justify-center px-4 pb-4">
      {children}
    </div>
  );
}

/** The one-line message shown in place of tiles (no lead chosen yet, a bare
 *  member) — same anchoring, so the canvas does not shift when it becomes a
 *  strip. */
export function ReadthroughNotice({ children }: { children: React.ReactNode }) {
  return (
    <StripShell>
      <div className="rounded-md border border-dashed border-line-2 bg-surface/95 px-3 py-2 text-xs text-ink-3 backdrop-blur">
        {children}
      </div>
    </StripShell>
  );
}

export function ReadthroughStrip<T extends ReadthroughTile>({
  tiles,
  onActivate,
}: {
  tiles: readonly T[];
  /** Configure this facet without leaving the canvas (DoD-3). Omitted leaves
   *  linked tiles as plain navigation. */
  onActivate?: (tile: T) => void;
}) {
  // Configured facets keep their full label+detail card; empty ones collapse
  // to an icon-only chip grouped after a divider (option 1a) — see the module
  // note for why this isn't just cosmetic.
  const full = tiles.filter((tile) => !tile.empty);
  const collapsed = tiles.filter((tile) => tile.empty);
  return (
    <StripShell>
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
