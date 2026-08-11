import type { ReactNode } from 'react';

import { cn } from '../../lib/utils';

/* Meridian rule 05 — status is an edge.

   A 3px bar down the left of a card or row is what lets a list of forty records
   be scanned for trouble at a glance. The alternative, a badge on every row,
   costs forty badges competing for attention and still reads slower. With the
   edge carrying the state, the badge beside it is free to say something the
   colour cannot ("Quarantined", "Never synced").

   Rendered as a pseudo-element so it hugs the container's own rounded corner
   and needs no extra box in the layout. */
export type EdgeTone = 'neutral' | 'good' | 'warn' | 'danger' | 'running' | 'live' | 'brand';

const TONE: Record<EdgeTone, string> = {
  neutral: 'before:bg-line-2',
  good: 'before:bg-good',
  warn: 'before:bg-warn',
  danger: 'before:bg-danger',
  running: 'before:bg-running',
  live: 'before:bg-live',
  brand: 'before:bg-brand',
};

/** The class string, for callers that own their own element (a `<tr>`, a card
 *  that is already a link). Pair with `pl-[19px]` so content clears the bar. */
export function statusEdge(tone: EdgeTone = 'neutral'): string {
  return cn(
    'relative before:absolute before:inset-y-0 before:left-0 before:w-[3px] before:content-[""]',
    TONE[tone],
  );
}

export interface StatusEdgeProps {
  tone?: EdgeTone;
  className?: string;
  children: ReactNode;
}

/** The wrapper form, for callers that just want a bordered block with an edge. */
export function StatusEdge({ tone = 'neutral', className, children }: StatusEdgeProps) {
  return <div className={cn(statusEdge(tone), className)}>{children}</div>;
}
