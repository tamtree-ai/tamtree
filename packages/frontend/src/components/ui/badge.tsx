import type { LucideIcon } from 'lucide-react';
import type { ReactNode } from 'react';

import { cn } from '../../lib/utils';

/* Badges take the small radius, not the pill. A pill reads as a *count* or a
   toggle; a badge is a state label, so squaring it off keeps it in the same
   family as the tags, inputs and buttons beside it.

   Sentence case on a soft tint, no outline, 500 weight (enterprise-ui-polish
   T8). The previous form (caps, tracking and a `currentColor` border, in the
   micro-label's voice) put a shouting, boxed word in nearly every row of every
   list, and a page of them read as alarm rather than state. The tint alone
   carries the tone, and the word carries the meaning (TC-D9), so the outline
   was a third signal saying the same thing. Callers pass sentence-case words;
   an acronym or a file extension ("MP4") stays as written.

   Padding is 2px/8px: the border's 1px went with the outline, and the
   horizontal step takes it back so a badge's width does not change. */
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
  /** A leading glyph, for a status worth a shape as well as a word. */
  icon?: LucideIcon;
  className?: string;
  children: ReactNode;
}

/** A status label — tone carries the state, never alone (TC-D9): the word
 * inside is always the load-bearing signal. */
export function Badge({ tone = 'neutral', icon: Icon, className, children }: BadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-sm px-2 py-[3px]',
        'text-xs font-medium whitespace-nowrap',
        TONE_CLASSES[tone],
        className,
      )}
    >
      {Icon && <Icon className="h-3 w-3 shrink-0" strokeWidth={2} aria-hidden />}
      {children}
    </span>
  );
}
