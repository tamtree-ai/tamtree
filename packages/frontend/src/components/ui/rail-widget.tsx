/**
 * A card in a page's right rail: an uppercase micro-label, an optional right
 * slot, and a body. Task 5.3 (C8).
 *
 * The mock's best structural instinct is that the left column is where you
 * *change* things and the rail is where you *learn* what they cost — so this
 * is read-only context by construction, not more form.
 *
 * `RailStat` is the label/value line the rail repeats. Values are
 * `tabular-nums` so a column of figures aligns and does not jitter as it
 * updates (D-AI14).
 */

import type { ReactNode } from 'react';

import { cn } from '../../lib/utils';

export interface RailWidgetProps {
  label: string;
  /** Small right-aligned text in the head — usually the window, e.g. "7 days". */
  right?: ReactNode;
  className?: string;
  children: ReactNode;
}

export function RailWidget({ label, right, className, children }: RailWidgetProps) {
  return (
    <section className={cn('rounded border border-hairline-2 bg-surface p-4', className)}>
      <div className="mb-3 flex items-center gap-2">
        <h3 className="flex-1 text-xs font-semibold tracking-[0.06em] text-ink-3 uppercase">
          {label}
        </h3>
        {right && <span className="text-xs text-ink-3">{right}</span>}
      </div>
      {children}
    </section>
  );
}

export function RailStat({
  label,
  value,
  className,
}: {
  label: ReactNode;
  value: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn('flex items-center justify-between gap-3 py-1 text-[13px]', className)}>
      <span className="min-w-0 text-ink-2">{label}</span>
      <span className="shrink-0 font-medium text-ink tabular-nums">{value}</span>
    </div>
  );
}

/**
 * The rail's empty state. Exists as its own export because IA10 makes this the
 * *common* case for a new agent, not an edge case: with no runs in the window
 * there is nothing measured, and a zero would read as a measurement.
 */
export function RailEmpty({ children }: { children: ReactNode }) {
  return <p className="text-[13px] text-ink-3">{children}</p>;
}
