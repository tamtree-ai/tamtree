/**
 * Run/step status → the demo's `.badge` vocabulary (status colors stay
 * reserved for state; copy in plain language — "Waiting for you", never
 * `awaiting_human`). Shared by the runs list, the run detail, and any
 * future screen that shows a run.
 */

import { cn } from '../lib/utils';

const BADGE: Record<string, { label: string; className: string; dot: boolean }> = {
  queued: { label: 'Queued', className: 'bg-neutral-soft text-ink-2', dot: false },
  running: { label: 'Running', className: 'bg-running-soft text-running-ink', dot: true },
  succeeded: { label: 'Succeeded', className: 'bg-good-soft text-good-ink', dot: true },
  failed: { label: 'Failed', className: 'bg-critical-soft text-critical-ink', dot: true },
  cancelled: { label: 'Cancelled', className: 'bg-neutral-soft text-ink-2', dot: false },
  skipped: { label: 'Skipped', className: 'bg-neutral-soft text-ink-2', dot: false },
  awaiting_human: {
    label: 'Waiting for you',
    className: 'bg-warning-soft text-warning-ink',
    dot: true,
  },
};

export function RunStatusBadge({ status }: { status: string }) {
  const spec = BADGE[status] ?? {
    label: status,
    className: 'bg-neutral-soft text-ink-2',
    dot: false,
  };
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2 py-0.5 text-[12px] font-semibold',
        spec.className,
      )}
    >
      {spec.dot && <span className="size-1.5 rounded-full bg-current" aria-hidden />}
      {spec.label}
    </span>
  );
}

/** Plain-language "Started by" copy: draft test runs read as manual tests. */
export function startedByLabel(run: { flow_version: number; trigger_type: string }): string {
  if (run.flow_version === 0) return 'Manual test';
  const labels: Record<string, string> = {
    api: 'API',
    webhook: 'Webhook',
    schedule: 'Schedule',
    chat: 'Chat',
  };
  return labels[run.trigger_type] ?? run.trigger_type;
}
