/**
 * OB2-T8: a run's guardrail rollup (`runs.trust_status`) as a badge — the
 * worst thing the checks did to that run, in the same plain-language voice
 * `RunStatusBadge` uses ("Sent to a human", never `escalate_to_human`).
 *
 * `clean` renders nothing. Most runs are clean, and a badge on every row
 * would spend the reader's attention on the runs that need none — the column
 * exists to make the handful that were acted on findable at a glance.
 *
 * Colour is never the only signal here either: the outcome word carries the
 * meaning, and the tone only has to be defensible (same rule as the Trust
 * feed's `actionTone`).
 */

import { cn } from '../lib/utils';

const BADGE: Record<string, { label: string; className: string }> = {
  flagged: { label: 'Flagged', className: 'bg-warning-soft text-warning-ink' },
  redacted: { label: 'Redacted', className: 'bg-neutral-soft text-ink-2' },
  regenerated: { label: 'Regenerated', className: 'bg-neutral-soft text-ink-2' },
  escalated: { label: 'Sent to a human', className: 'bg-warning-soft text-warning-ink' },
  blocked: { label: 'Blocked', className: 'bg-critical-soft text-critical-ink' },
};

/** The label alone, for prose and for tests. Empty string for `clean`. */
export const trustStatusLabel = (status: string): string => BADGE[status]?.label ?? '';

export function TrustStatusBadge({ status }: { status: string }) {
  const spec = BADGE[status];
  if (!spec) return null; // clean, or a rung this build does not know
  return (
    <span
      className={cn(
        'inline-flex items-center whitespace-nowrap rounded-full px-2 py-0.5 text-[12px] font-semibold',
        spec.className,
      )}
    >
      {spec.label}
    </span>
  );
}
