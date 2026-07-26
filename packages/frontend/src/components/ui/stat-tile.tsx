import type { ReactNode } from 'react';

/** A single hero number with its label and a plain-language detail line —
 * shared by DashboardPage and the Trust page's "recent activity" tiles. */
export interface StatTileProps {
  label: string;
  value: ReactNode;
  detail: ReactNode;
}

export function StatTile({ label, value, detail }: StatTileProps) {
  return (
    <div className="rounded border border-hairline bg-surface p-4 shadow-card">
      <div className="text-[12px] font-medium text-ink-3">{label}</div>
      <div className="font-display mt-1.5 text-[26px] font-semibold leading-none text-ink tabular-nums">
        {value}
      </div>
      <div className="mt-2 text-[12.5px] text-ink-2">{detail}</div>
    </div>
  );
}
