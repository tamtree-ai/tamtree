import type { ReactNode } from 'react';

import { Label } from '../components/ui';
import { cn } from '../lib/utils';

/** A labelled field block — micro label, control, optional one-line hint. */
export function PanelField({
  label,
  htmlFor,
  required,
  hint,
  className,
  children,
}: {
  label: string;
  htmlFor?: string;
  required?: boolean;
  hint?: string | null;
  /** Tighter vertical rhythm for compact rows (e.g. agent picker). */
  className?: string;
  children: ReactNode;
}) {
  return (
    <div className={cn('flex flex-col gap-1.5', className)}>
      <Label htmlFor={htmlFor}>
        {label}
        {required && <span className="ml-0.5 text-danger-ink">*</span>}
      </Label>
      {children}
      {hint && <p className="text-[11.5px] leading-snug text-ink-3">{hint}</p>}
    </div>
  );
}
