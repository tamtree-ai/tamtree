import type { LucideIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { cn } from '../../lib/utils';

/* Meridian's empty state: a 44px icon tile, a title, at most 44ch of
   explanation, then the action.

   The four list states are deliberately *different* copy, not one component
   with a swapped string — "No agents yet" teaches what an agent is and offers
   to make one; "No agents match 'escalat'" names the search and the filters
   still narrowing it, and offers to clear them. Shipping only the happy state
   is the most common way a screen fails in production, and shipping one empty
   state for both cases is the second. */
export interface EmptyStateProps {
  /** Decoration only — the title carries the meaning. */
  icon?: LucideIcon;
  title: ReactNode;
  detail?: ReactNode;
  action?: ReactNode;
  /** Dashed border for a genuinely empty container; plain for "no results". */
  variant?: 'empty' | 'results';
  className?: string;
}

export function EmptyState({
  icon: Icon,
  title,
  detail,
  action,
  variant = 'empty',
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        'flex flex-col items-center justify-center rounded border bg-surface px-6 py-12 text-center',
        variant === 'empty' ? 'border-dashed border-line-2' : 'border-line',
        className,
      )}
    >
      {Icon && (
        <span
          aria-hidden
          className="mb-4 grid size-11 place-items-center rounded-md bg-surface-2 text-ink-3"
        >
          <Icon size={20} strokeWidth={1.6} />
        </span>
      )}
      <p className="text-base font-[580] text-ink">{title}</p>
      {detail && <p className="mt-1.5 max-w-[44ch] text-sm text-ink-3">{detail}</p>}
      {action && <div className="mt-4 flex items-center gap-2.5">{action}</div>}
    </div>
  );
}
