import type { ReactNode } from 'react';

import { cn } from '../../lib/utils';

export interface EmptyStateProps {
  title: ReactNode;
  detail?: ReactNode;
  action?: ReactNode;
  className?: string;
}

/** The dashed-border "nothing here yet" card repeated across every list page
 * and the route-map `Placeholder` — one honest, plain-language empty state. */
export function EmptyState({ title, detail, action, className }: EmptyStateProps) {
  return (
    <div
      className={cn(
        'flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center',
        className,
      )}
    >
      <p className="text-sm text-ink-2">{title}</p>
      {detail && <p className="mt-1 text-xs text-ink-3">{detail}</p>}
      {action}
    </div>
  );
}
