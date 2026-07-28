/**
 * The dot-separated fact row that sits above a page title — "v3 · Used by 2
 * workflows · 1,247 runs" — and the haloed status dot that can lead it.
 *
 * Extracted from the agent-page mock (task 5.1, C2). Kept generic because the
 * same row belongs on flows, runs and the agents list: a handful of short,
 * equally-weighted facts, none of which earns a badge.
 */

import type { ReactNode } from 'react';

import { cn } from '../../lib/utils';

export type StatusTone = 'good' | 'warning' | 'critical' | 'neutral' | 'running';

/* The halo is `0 0 0 3px <tone>-soft`, so the dot reads at a glance without
   growing. Tone never travels alone (TC-D9) — `label` is the load-bearing
   signal and is always rendered. */
const DOT_TONE: Record<StatusTone, string> = {
  good: 'bg-good shadow-[0_0_0_3px_var(--good-soft)]',
  warning: 'bg-warning shadow-[0_0_0_3px_var(--warning-soft)]',
  critical: 'bg-critical shadow-[0_0_0_3px_var(--critical-soft)]',
  neutral: 'bg-ink-3 shadow-[0_0_0_3px_var(--neutral-soft)]',
  running: 'bg-running shadow-[0_0_0_3px_var(--running-soft)]',
};

const LABEL_TONE: Record<StatusTone, string> = {
  good: 'text-good-ink',
  warning: 'text-warning-ink',
  critical: 'text-critical-ink',
  neutral: 'text-ink-3',
  running: 'text-running-ink',
};

export function StatusDot({
  tone = 'neutral',
  label,
  className,
}: {
  tone?: StatusTone;
  label: string;
  className?: string;
}) {
  return (
    <span className={cn('inline-flex items-center gap-2 font-medium', LABEL_TONE[tone], className)}>
      <span aria-hidden className={cn('size-[7px] shrink-0 rounded-full', DOT_TONE[tone])} />
      {label}
    </span>
  );
}

export interface MetaBarProps {
  /** Short facts, rendered in order and separated by `·`. Falsy entries are
   *  dropped, so a caller can inline a condition without building an array. */
  items: ReactNode[];
  className?: string;
}

/** A `·`-separated row of small facts. The separators are decorative — screen
 *  readers get the items, not the punctuation. */
export function MetaBar({ items, className }: MetaBarProps) {
  const shown = items.filter(Boolean);
  if (shown.length === 0) return null;
  return (
    <div className={cn('flex flex-wrap items-center gap-2 text-sm text-ink-3', className)}>
      {shown.map((item, i) => (
        // Index keys are correct here: these are positional facts with no
        // identity of their own, and the list is never reordered in place.
        <span key={i} className="inline-flex items-center gap-2">
          {i > 0 && (
            <span aria-hidden className="text-ink-3/60">
              ·
            </span>
          )}
          {item}
        </span>
      ))}
    </div>
  );
}
