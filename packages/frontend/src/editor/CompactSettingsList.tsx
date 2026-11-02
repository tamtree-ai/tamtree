import type { ReactNode } from 'react';

import { cn } from '../lib/utils';
import { usePanelScale } from './steppanel/panel-scale';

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
        'divide-y divide-line overflow-hidden rounded-lg border border-line bg-surface',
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
  error,
  errorId,
  children,
}: {
  label: string;
  hint?: string | null;
  /** What is wrong with the value — the row tints and says so under the hint.
   *  `errorId` lets the control point at it (`aria-describedby`). */
  error?: string | null;
  errorId?: string;
  children: ReactNode;
}) {
  // V1: 13px help in the workbench, where the panel reads as a form.
  const hintSize = usePanelScale() === 'workbench' ? 'text-sm' : 'text-xs';
  return (
    <div
      className={cn(
        'flex items-center justify-between gap-3.5 px-3.5 py-[11px]',
        error && 'bg-danger-soft',
      )}
    >
      <div className="min-w-0 flex flex-col gap-0.5">
        <span className="text-sm font-bold text-ink">{label}</span>
        {hint && <span className={cn(hintSize, 'leading-snug text-ink-3')}>{hint}</span>}
        {error && (
          <span id={errorId} className={cn(hintSize, 'font-semibold leading-snug text-danger-ink')}>
            {error}
          </span>
        )}
      </div>
      <div className="shrink-0">{children}</div>
    </div>
  );
}
