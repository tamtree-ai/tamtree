/**
 * EntityCard — the card a `CardGrid` listing composes for one item (task 6.2,
 * L5). Two defects the mock had that must not be reproduced (review §5):
 *
 * 1. The card itself is a plain `<div>` — the *title* is the real `<Link>`,
 *    stretched over the whole card with `after:absolute after:inset-0`. Never
 *    nest a `<button>` inside an `<a>`; this is how the whole-card-click
 *    affordance is done without that.
 * 2. `actions` reveal on `group-hover` *and* `group-focus-within`, and are
 *    never `display:none` — a keyboard user must be able to reach them, and
 *    they sit in a `relative z-10` wrapper so they stay clickable above the
 *    title's overlay anchor.
 */

import type { ReactNode } from 'react';
import { Link } from 'react-router';

import { cn } from '../../lib/utils';
import { Skeleton } from './skeleton';
import { statusEdge, type EdgeTone } from './status-edge';

export interface EntityCardProps {
  /** The whole card navigates here (via the title's stretched `<Link>`). */
  to: string;
  /**
   * A full-width band above everything else, bleeding to the card's own
   * edges and corner radius (templates-page R2) — e.g. a generated cover
   * image. Optional and rare: most records have no visual of their own, so
   * this is not `leading`'s replacement, just an additional slot above it.
   * The caller owns the aspect ratio; this only cancels the card's padding.
   */
  cover?: ReactNode;
  leading?: ReactNode;
  /** Two lines before it clamps. A record's name is its identity — see the
   *  render for why this is not `truncate`. */
  title: ReactNode;
  /** e.g. `<Identifier>v35</Identifier>`. */
  badge?: ReactNode;
  /** Clamped to 2 lines. */
  description?: ReactNode;
  /** Typically a row of `CountChip`s. */
  chips?: ReactNode;
  /** A slot between `chips` and `footer` for a sparkline + stats row. */
  metrics?: ReactNode;
  /** e.g. a model pill, a sparkline. */
  footer?: ReactNode;
  /** Hover/focus-revealed controls — never the card's only way to act. */
  actions?: ReactNode;
  /** Task 7.4: a leading affordance next to `actions` whose own visibility
   *  the caller controls (e.g. a pin toggle that stays visible once pinned,
   *  unlike `actions`, which is always hover/focus-only). */
  pin?: ReactNode;
  /**
   * The card's status, drawn as a 3px left edge (Meridian rule 05).
   *
   * An edge rather than a tinted border, which is what this used to be: a
   * whole border in warn or danger makes the *card* look like the problem, and
   * at three-across it turns a grid into a colour field. The edge puts the
   * signal on one axis so forty records can be scanned down it, and leaves the
   * border doing its one job of saying where the card ends.
   *
   * Never the sole signal (TC-D9) — the caller still surfaces the reason in a
   * chip, badge or the identity tile.
   */
  tone?: EdgeTone;
  className?: string;
}

export function EntityCard({
  to,
  cover,
  leading,
  title,
  badge,
  description,
  chips,
  metrics,
  footer,
  actions,
  pin,
  tone = 'neutral',
  className,
}: EntityCardProps) {
  return (
    <div
      className={cn(
        'group relative flex min-h-[128px] flex-col gap-3 rounded border border-line bg-surface',
        // The extra 3px of left padding is the edge's width, so the content
        // column still starts 16px from the card's inside face.
        'py-4 pr-4 pl-[19px]',
        // The whole face is a link, so it answers the pointer like one: the
        // border firms up and `.card-emboss` lifts it a pixel on a lit top
        // edge. One clock for both, matching the button's.
        'card-emboss transition-[border-color,box-shadow,transform] duration-[110ms] ease-[cubic-bezier(0.2,0.6,0.3,1)] hover:border-line-strong',
        statusEdge(tone),
        className,
      )}
    >
      {cover && (
        // Cancels the card's own padding so the cover bleeds to all three
        // free edges and nests into the card's top corners; the status edge
        // (an inset `::before`) still shows through the 3px left strip.
        <div className="-mr-4 -ml-[19px] -mt-4 overflow-hidden rounded-t-[13px]">{cover}</div>
      )}
      <div className="flex items-start gap-3">
        {leading}
        <div className="min-w-0 flex-1">
          <div className="flex items-start gap-2">
            {/* Two lines, not one. Single-line `truncate` rendered a
                90-character record name as about 28 characters with no
                tooltip and no second line — and the name is the card's own
                link text, the one thing on it that says which record this is.
                Names here are user-chosen and frequently long; a second line
                is cheaper than an unidentifiable card. `title` gives the rest
                to a hover for the cases two lines still cannot hold. */}
            <Link
              to={to}
              title={typeof title === 'string' ? title : undefined}
              className="min-w-0 line-clamp-2 text-base font-medium text-ink after:absolute after:inset-0 hover:underline"
            >
              {title}
            </Link>
            {badge}
          </div>
          {description && (
            <div className="mt-0.5 line-clamp-2 text-xs text-ink-3">{description}</div>
          )}
        </div>
      </div>

      {chips && <div className="flex flex-wrap items-center gap-1.5">{chips}</div>}

      {metrics}

      {footer && (
        /* Wraps rather than squeezing. When the footer's contents genuinely
           do not fit the column, a second line is a better answer than
           shrinking whichever child happens to be the shrinkable one. */
        <div className="mt-auto flex flex-wrap items-center justify-between gap-x-2 gap-y-1 text-xs text-ink-3">
          {footer}
        </div>
      )}

      {(actions || pin) && (
        <div className="absolute right-3 top-3 z-10 flex items-center gap-1">
          {pin}
          {actions && (
            <div className="flex gap-1 opacity-0 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100">
              {actions}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/**
 * A card skeleton shaped like `EntityCard`, so the loading→loaded swap does
 * not reflow. It lives in this file rather than beside `Skeleton` on purpose:
 * the only thing that keeps the two shapes in step is editing them together,
 * and five listing pages had each drifted their own copy.
 */
export function EntityCardSkeleton() {
  return (
    <div className="flex min-h-[128px] flex-col gap-3 rounded border border-line bg-surface p-4">
      <div className="flex items-center gap-3">
        <Skeleton className="h-10 w-10 shrink-0 rounded-md" />
        <Skeleton className="h-4 w-32" />
      </div>
      <Skeleton className="h-3 w-full" />
      <Skeleton className="h-3 w-4/5" />
      <div className="mt-auto flex gap-2">
        <Skeleton className="h-4 w-16" />
        <Skeleton className="h-4 w-16" />
      </div>
    </div>
  );
}
