import type { ReactNode } from 'react';

import { cn } from '../../lib/utils';

export type BadgeTone = 'neutral' | 'brand' | 'good' | 'warning' | 'critical' | 'serious';

const TONE_CLASSES: Record<BadgeTone, string> = {
  neutral: 'bg-neutral-soft text-ink-2',
  brand: 'bg-brand-soft text-brand',
  good: 'bg-good-soft text-good-ink',
  warning: 'bg-warning-soft text-warning-ink',
  critical: 'bg-critical-soft text-critical-ink',
  // Stronger than warning, short of critical — a real consequence (e.g. a
  // mandatory policy) that isn't broken or unsafe.
  serious: 'bg-serious-soft text-serious-ink',
};

export interface BadgeProps {
  tone?: BadgeTone;
  /** 'sm' (default) matches the enforcement-style pills; 'xs' matches inline
   * status chips. */
  size?: 'sm' | 'xs';
  className?: string;
  children: ReactNode;
}

/** A rounded status pill — tone carries the state, never alone (TC-D9): the
 * word inside is always the load-bearing signal. */
export function Badge({ tone = 'neutral', size = 'sm', className, children }: BadgeProps) {
  return (
    <span
      className={cn(
        'rounded-full',
        size === 'sm' ? 'px-2 py-0.5 text-[12px] font-semibold' : 'px-2 py-0.5 text-[11.5px] font-medium',
        TONE_CLASSES[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}
