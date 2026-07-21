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
  'flex items-center gap-2 rounded-[10px] border border-hairline bg-surface px-2.5 py-1.5 text-left shadow-card hover:border-brand hover:shadow-card-lg';

function TileBody({ tile }: { tile: ReadthroughTile }) {
  return (
    <>
      <span
        aria-hidden
        className={cn(
          'flex h-[22px] w-[22px] shrink-0 items-center justify-center rounded-[6px] text-[11px]',
          subTile.className,
        )}
      >
        {tile.glyph}
      </span>
      <span className="min-w-0 leading-tight">
        <span className="flex items-center gap-1.5 text-[11px] font-[650] text-ink">
          {tile.label}
          {tile.badge && (
            <span className="rounded-full bg-neutral-soft px-1.5 py-px text-[9.5px] font-semibold text-ink-2">
              {tile.badge}
            </span>
          )}
        </span>
        <span className="block truncate text-[10.5px] text-ink-3">{tile.detail}</span>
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
  // The badge is part of the accessible name, not decoration — "the crew set
  // this, not the agent" is exactly what a screen-reader user needs too.
  const label = `${tile.label}: ${tile.detail}${tile.badge ? ` (${tile.badge})` : ''}`;
  const className = cn(TILE_CLASS, tile.empty && 'opacity-60');

  if (tile.href === null) {
    return (
      <button
        type="button"
        title={label}
        aria-label={label}
        className={className}
        onClick={() => onActivate?.(tile)}
      >
        <TileBody tile={tile} />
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
      <TileBody tile={tile} />
    </Link>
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
      <div className="rounded-[10px] border border-dashed border-hairline-2 bg-surface/95 px-3 py-2 text-[11.5px] text-ink-3 shadow-card backdrop-blur">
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
  return (
    <StripShell>
      <div className="pointer-events-auto flex max-w-full flex-wrap items-center justify-center gap-1.5 rounded-[12px] border border-hairline bg-surface/90 p-1.5 shadow-card backdrop-blur">
        {tiles.map((tile) => (
          <TileCard key={tile.kind} tile={tile} onActivate={onActivate} />
        ))}
      </div>
    </StripShell>
  );
}
