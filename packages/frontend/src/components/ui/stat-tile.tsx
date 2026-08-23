import type { ReactNode } from 'react';

import { cn } from '../../lib/utils';

/** A single hero number with its label and a plain-language detail line —
 * shared by DashboardPage and the Trust page's "recent activity" tiles.
 * `label` stays on one line (B5) and `detail` is pinned to the bottom via
 * `margin-top:auto`, so every tile in a row lands its number on the same
 * baseline regardless of how long its own detail text runs. */
export interface StatTileProps {
  label: ReactNode;
  value: ReactNode;
  detail: ReactNode;
  /**
   * `alert` warns (warning-ink number); `danger` states a loss (danger-ink);
   * `muted` de-emphasises (e.g. a feature that isn't set up yet). Omit for the
   * default ink number.
   *
   * `danger` exists because the run detail's design paints two of a failed
   * run's four tiles red — *Stopped at step 4* and the `0` items that came out
   * of it — and `alert` was the only non-default tone here, so both rendered
   * amber. Amber is "look at this"; a run that stopped and threw away 128 items
   * is not a warning about something that might happen.
   */
  tone?: 'alert' | 'danger' | 'muted';
  /** A trend indicator next to the label. `direction` is the caller's
   * semantics, not derived from the sign of a number — e.g. spend going up
   * is not good news — so `StatTile` takes no opinion on which way is good. */
  delta?: { label: string; direction: 'up' | 'down' | 'flat' };
}

const DELTA_TONE: Record<'up' | 'down' | 'flat', string> = {
  up: 'text-good-ink',
  down: 'text-danger-ink',
  flat: 'text-ink-3',
};

const DELTA_WORD: Record<'up' | 'down' | 'flat', string> = {
  up: 'increase',
  down: 'decrease',
  flat: 'no change',
};

export function StatTile({ label, value, detail, tone, delta }: StatTileProps) {
  return (
    /* `px-4 py-3.5` is the design's `.tile{padding:14px 16px}`, not `p-4`:
       a tile is wider than it is tall and the vertical padding is the half
       that shows. */
    <div className="flex flex-col rounded border border-line bg-surface px-4 py-3.5">
      <div className="flex h-[18px] items-center justify-between gap-2">
        {/* The design's `.tile .k` — 11px, 600, `letter-spacing:.06em`,
            uppercase. This is the product's own micro-label idiom (it is what
            `RunDetailsFold` already draws its cell headings in); the tile had
            been setting it in sentence case at 500, which is the same size as
            the label under the number and so read as a second detail line
            rather than as the tile's name. */}
        <span className="whitespace-nowrap text-xs font-semibold tracking-[0.06em] text-ink-3 uppercase">
          {label}
        </span>
        {delta && (
          <span
            className={cn(
              'whitespace-nowrap text-xs font-medium tabular-nums',
              DELTA_TONE[delta.direction],
            )}
          >
            <span className="sr-only">{DELTA_WORD[delta.direction]}: </span>
            <span>{delta.label}</span>
          </span>
        )}
      </div>
      <div
        className={cn(
          /* The design's `.tile .v`: 24px/650 on a 1.15 line box, 5px under
             the label. It had been 26/640 on `leading-none` — a figure a step
             larger sitting a step tighter, which crowds a descender in
             `Stopped at step 4` against the detail line below it. */
          'mt-[5px] text-[24px] leading-[1.15] font-[650] tracking-[-0.02em] tabular-nums',
          tone === 'alert'
            ? 'text-warn-ink'
            : tone === 'danger'
              ? 'text-danger-ink'
              : tone === 'muted'
                ? 'text-ink-3'
                : 'text-ink',
        )}
      >
        {value}
      </div>
      {/* `.tile .d` is `--ink-3` at 3px, one ink step quieter than the label
          it explains. `mt-auto` is this component's own and stays: it is what
          lands every tile's number on one baseline when the details run to
          different lengths (see the note above), and it costs nothing on the
          one-line details the design draws. */}
      <div className="mt-auto pt-[3px] text-sm text-ink-3">{detail}</div>
    </div>
  );
}
