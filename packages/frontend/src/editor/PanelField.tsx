import type { ReactNode } from 'react';

import { Label } from '../components/ui';
import { cn } from '../lib/utils';
import { usePanelScale } from './steppanel/panel-scale';

/** A labelled field block — micro label, control, optional one-line hint. */
export function PanelField({
  label,
  htmlFor,
  required,
  hint,
  error,
  errorId,
  className,
  children,
}: {
  label: string;
  htmlFor?: string;
  required?: boolean;
  hint?: string | null;
  /** What is wrong with the value, said under the hint — the full-width twin of
   *  `CompactSettingRow`'s error. `errorId` lets the control point at it. */
  error?: string | null;
  errorId?: string;
  /** Tighter vertical rhythm for compact rows (e.g. agent picker). */
  className?: string;
  children: ReactNode;
}) {
  // The workbench reads as a form: help at 13px, never 11px grey on grey (V1).
  const hintSize = usePanelScale() === 'workbench' ? 'text-sm' : 'text-xs';
  return (
    <div className={cn('flex flex-col gap-1.5', className)}>
      <Label htmlFor={htmlFor}>
        {label}
        {required && <span className="ml-0.5 text-danger-ink">*</span>}
      </Label>
      {children}
      {hint && <p className={cn(hintSize, 'leading-snug text-ink-3')}>{hint}</p>}
      {error && (
        <p id={errorId} className={cn(hintSize, 'font-semibold leading-snug text-danger-ink')}>
          {error}
        </p>
      )}
    </div>
  );
}
