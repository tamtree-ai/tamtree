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

/** One param as a row of a settings card: label → hint → error on the left,
 *  the control on the right. `stacked` drops the control under the text for
 *  values that need the width (expressions, JSON, pickers) — same card, same
 *  padding, same error slot, so every field in the panel reads one way. */
export function CompactSettingRow({
  label,
  required,
  hint,
  error,
  errorId,
  stacked,
  children,
}: {
  label: string;
  required?: boolean;
  hint?: string | null;
  /** What is wrong with the value — the row tints and says so under the hint.
   *  `errorId` lets the control point at it (`aria-describedby`). */
  error?: string | null;
  errorId?: string;
  stacked?: boolean;
  children: ReactNode;
}) {
  // V1: 13px help in the workbench, where the panel reads as a form.
  const hintSize = usePanelScale() === 'workbench' ? 'text-sm' : 'text-xs';
  return (
    <div
      className={cn(
        stacked
          ? 'flex flex-col gap-2 px-3.5 py-[11px]'
          : 'flex items-center justify-between gap-3.5 px-3.5 py-[11px]',
        error && 'bg-danger-soft',
      )}
    >
      <div className="min-w-0 flex flex-col gap-0.5">
        <label className="text-sm font-bold text-ink">
          {label}
          {required && <span className="ml-0.5 text-danger-ink">*</span>}
        </label>
        {hint && <span className={cn(hintSize, 'leading-snug text-ink-3')}>{hint}</span>}
        {error && (
          <span id={errorId} className={cn(hintSize, 'font-semibold leading-snug text-danger-ink')}>
            {error}
          </span>
        )}
      </div>
      <div className={stacked ? 'min-w-0' : 'shrink-0'}>{children}</div>
    </div>
  );
}
