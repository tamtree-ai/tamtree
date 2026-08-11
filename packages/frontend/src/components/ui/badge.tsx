import type { ReactNode } from 'react';

import { cn } from '../../lib/utils';

export type BadgeTone = 'neutral' | 'brand' | 'good' | 'warn' | 'danger' | 'running' | 'live';

const TONE_CLASSES: Record<BadgeTone, string> = {
  neutral: 'bg-neutral-soft text-ink-2',
  brand: 'bg-brand-soft text-brand',
  good: 'bg-good-soft text-good-ink',
  warn: 'bg-warn-soft text-warn-ink',
  // `serious` folded into `danger` with the Meridian migration. It existed as
  // a step between warn and critical — a real consequence (a mandatory policy)
  // that isn't broken or unsafe — but Meridian reserves one hue per state, and
  // a third severity shade between amber and rose was not distinguishable at
  // badge size. The word inside the badge carries that nuance instead.
  danger: 'bg-danger-soft text-danger-ink',
  running: 'bg-running-soft text-running-ink',
  // "Happening right now", never a success colour.
  live: 'bg-live-soft text-live-ink',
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
