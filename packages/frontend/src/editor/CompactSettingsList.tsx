import type { ReactNode } from 'react';

import { cn } from '../lib/utils';

/** Tight key/value rows — toggles, counts, selects — in one bordered card. */
export function CompactSettingsList({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <div
      className={cn(
        'divide-y divide-line overflow-hidden rounded-[14px] border border-line bg-surface',
        className,
      )}
    >
      {children}
    </div>
  );
}

export function CompactSettingRow({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string | null;
  children: ReactNode;
}) {
  return (
    <div className="flex items-center justify-between gap-3.5 px-3.5 py-[11px]">
      <div className="min-w-0 flex flex-col gap-0.5">
        <span className="text-[13.5px] font-bold text-ink">{label}</span>
        {hint && <span className="text-[11.5px] leading-snug text-ink-3">{hint}</span>}
      </div>
      <div className="shrink-0">{children}</div>
    </div>
  );
}
