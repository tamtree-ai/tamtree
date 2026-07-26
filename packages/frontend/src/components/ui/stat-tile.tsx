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
}

export function StatTile({ label, value, detail, tone }: StatTileProps) {
  return (
    <div className="flex flex-col rounded border border-hairline bg-surface p-4 shadow-card">
      <div className="flex h-[18px] items-center whitespace-nowrap text-[12px] font-medium text-ink-3">
        {label}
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
