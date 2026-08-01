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
  /** `alert` warns (warning-ink number); `muted` de-emphasises (e.g. a
   * feature that isn't set up yet). Omit for the default ink number. */
  tone?: 'alert' | 'muted';
  /** A trend indicator next to the label. `direction` is the caller's
   * semantics, not derived from the sign of a number — e.g. spend going up
   * is not good news — so `StatTile` takes no opinion on which way is good. */
  delta?: { label: string; direction: 'up' | 'down' | 'flat' };
}

const DELTA_TONE: Record<'up' | 'down' | 'flat', string> = {
  up: 'text-good-ink',
  down: 'text-critical-ink',
  flat: 'text-ink-3',
};

const DELTA_WORD: Record<'up' | 'down' | 'flat', string> = {
  up: 'increase',
  down: 'decrease',
  flat: 'no change',
};

export function StatTile({ label, value, detail, tone, delta }: StatTileProps) {
  return (
    <div className="flex flex-col rounded border border-hairline bg-surface p-4 shadow-card">
      <div className="flex h-[18px] items-center justify-between gap-2">
        <span className="whitespace-nowrap text-[12px] font-medium text-ink-3">{label}</span>
        {delta && (
          <span
            className={cn(
              'whitespace-nowrap text-[12px] font-medium tabular-nums',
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
          'font-display mt-1.5 text-[26px] font-semibold leading-none tabular-nums',
          tone === 'alert' ? 'text-warning-ink' : tone === 'muted' ? 'text-ink-3' : 'text-ink',
        )}
      >
        {value}
      </div>
      <div className="mt-auto pt-2.5 text-[12.5px] text-ink-2">{detail}</div>
    </div>
  );
}
