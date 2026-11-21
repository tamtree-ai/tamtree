/**
 * StatStrip — the responsive row of stat tiles every dashboard-shaped page
 * needs (task 6.3, L6). `DashboardPage.tsx`'s hand-rolled grid class,
 * lifted so it stops being copied.
 */

import type { ReactNode } from 'react';

import { cn } from '../../lib/utils';
import { Button } from './button';

export interface StatStripProps {
  items?: ReactNode[];
  className?: string;
  children?: ReactNode;
  /**
   * The query behind the tiles failed. The tiles still render (each shows
   * `—`, never a fabricated `0`, IA10) and one line under the row says so,
   * with a single Retry: four tiles fed by one fetch fail together, so they
   * get one recovery action, not four.
   */
  error?: { onRetry: () => void; retrying?: boolean };
}

export function StatStrip({ items, className, children, error }: StatStripProps) {
  const grid = (
    <div className={cn('grid gap-3 sm:grid-cols-2 lg:grid-cols-4', !error && className)}>
      {items ?? children}
    </div>
  );
  if (!error) return grid;
  return (
    <div className={className}>
      {grid}
      <p role="alert" className="mt-2 flex items-center gap-2 text-sm text-ink-3">
        Couldn’t load these numbers.
        <Button variant="ghost" size="sm" loading={error.retrying} onClick={error.onRetry}>
          Retry
        </Button>
      </p>
    </div>
  );
}
