/**
 * StatStrip — the responsive row of stat tiles every dashboard-shaped page
 * needs (task 6.3, L6). `DashboardPage.tsx`'s hand-rolled grid class,
 * lifted so it stops being copied.
 */

import type { ReactNode } from 'react';

import { cn } from '../../lib/utils';

export interface StatStripProps {
  items?: ReactNode[];
  className?: string;
  children?: ReactNode;
}

export function StatStrip({ items, className, children }: StatStripProps) {
  return (
    <div className={cn('grid gap-4 sm:grid-cols-2 lg:grid-cols-4', className)}>
      {items ?? children}
    </div>
  );
}
