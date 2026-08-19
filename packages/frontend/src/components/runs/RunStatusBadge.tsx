/**
 * Run/step status → the demo's `.badge` vocabulary (status colors stay
 * reserved for state; copy in plain language — "Waiting for you", never
 * `awaiting_human`). Shared by the runs list, the run detail, and any
 * future screen that shows a run.
 *
 * **D-V1 (phase 2): the words are the plain ones, and there is one set of
 * them.** `Succeeded` became **Done** and `Cancelled` became **Stopped** — the
 * first because "succeeded" is a word about a process rather than about a
 * person's work, the second because *Stopped* is what the button that did it
 * says and the reader should recognise their own action. The map is exported
 * because it was being re-typed: `RunChip` kept a second copy, `statusWord`
 * a third, and a run described as *Succeeded* on the canvas chip and *Done*
 * on the page beside it is worse than either word alone.
 */

import { cn } from '../../lib/utils';

/** The one set of words for a run's state, for every surface that names one.
 *  Import this rather than re-typing a case — see the note above. */
export const RUN_STATUS_WORD: Record<string, string> = {
  queued: 'Queued',
  running: 'Running',
  succeeded: 'Done',
  failed: 'Failed',
  cancelled: 'Stopped',
  skipped: 'Skipped',
  awaiting_human: 'Waiting for you',
};

const BADGE: Record<string, { className: string; dot: boolean }> = {
  queued: { className: 'bg-neutral-soft text-ink-2', dot: false },
  running: { className: 'bg-running-soft text-running-ink', dot: true },
  succeeded: { className: 'bg-good-soft text-good-ink', dot: true },
  failed: { className: 'bg-danger-soft text-danger-ink', dot: true },
  cancelled: { className: 'bg-neutral-soft text-ink-2', dot: false },
  skipped: { className: 'bg-neutral-soft text-ink-2', dot: false },
  awaiting_human: { className: 'bg-warn-soft text-warn-ink', dot: true },
};

export function RunStatusBadge({ status, dense }: { status: string; dense?: boolean }) {
  const spec = BADGE[status] ?? { className: 'bg-neutral-soft text-ink-2', dot: false };
  const label = RUN_STATUS_WORD[status] ?? status;
  return (
    <span
      className={cn(
        'inline-flex items-center whitespace-nowrap rounded-full py-0.5 font-semibold',
        // `dense` is the run drawer's scale (see `Table`'s density note): the
        // badge sits in a 12px row beside a 12px tree, and a 14px pill in it is
        // the loudest thing on a surface where status is not the headline.
        dense ? 'gap-1 px-1.5 text-xs' : 'gap-1.5 px-2 text-sm',
        spec.className,
      )}
    >
      {spec.dot && <span className="size-1.5 rounded-full bg-current" aria-hidden />}
      {label}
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
