import type { ReactNode } from 'react';

import { cn } from '../../lib/utils';

/* Meridian badges take the small radius, not the pill, and set in caps.

   A pill reads as a *count* or a toggle; a badge is a state label, so squaring
   it off keeps it in the same family as the tags, inputs and buttons beside it,
   and the caps put it in the same voice as the micro-label used for every other
   label in the system. Caps need the tracking.

   The 1px border is `currentColor`, so the outline tracks each tone's ink for
   free and a new tone can never be added with a border that disagrees with its
   text. Padding is 2px/7px rather than 3px/8px because the border adds the
   difference back — adding the outline did not quietly grow every badge. */
export type BadgeTone =
  | 'neutral'
  | 'brand'
  | 'good'
  | 'warn'
  | 'danger'
  | 'running'
  | 'live';

const TONE_CLASSES: Record<BadgeTone, string> = {
  neutral: 'bg-neutral-soft text-neutral-ink',
  brand: 'bg-brand-soft text-brand-ink',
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
  className?: string;
  children: ReactNode;
}

/** A status label — tone carries the state, never alone (TC-D9): the word
 * inside is always the load-bearing signal. */
export function Badge({ tone = 'neutral', className, children }: BadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-sm border border-current px-[7px] py-[2px]',
        'text-xs font-[640] tracking-[0.05em] whitespace-nowrap uppercase',
        TONE_CLASSES[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}
