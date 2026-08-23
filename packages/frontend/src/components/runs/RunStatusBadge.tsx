/**
 * Run/step status → the demo's `.badge` vocabulary (status colors stay
 * reserved for state; copy in plain language — "Waiting for you", never
 * `awaiting_human`). Shared by the runs list, the run detail, and any
 * future screen that shows a run.
 *
 * **§4.4: icon + word + colour, never colour alone.** The dot this badge used
 * to carry said only *there is a state here*; a glyph says which one, and the
 * three statuses that had no dot at all — queued, stopped, skipped — said
 * nothing but their tint, which is the exact case 1.4.1 exists for.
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

import {
  AlertTriangle,
  Check,
  CircleStop,
  Clock,
  Loader2,
  Minus,
  Pause,
  type LucideIcon,
} from 'lucide-react';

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

/**
 * §4.4: **status is never colour alone.** Check, alert, spinner, pause, stop,
 * dash — a shape per state, so the badge survives greyscale, a colour-blind
 * reader and a screenshot in a ticket (WCAG 1.4.1).
 *
 * A wider map than `RUN_STATUS_WORD` on purpose. `idle` and `stale` have no
 * badge *word* — the first needs to know whether the run is over and the second
 * is a state no run is ever in (see `statusWord`) — but neither is ambiguous as
 * a *glyph*, and the run tree draws rows in both.
 */
export const RUN_STATUS_ICON: Record<string, LucideIcon> = {
  queued: Clock,
  running: Loader2,
  succeeded: Check,
  failed: AlertTriangle,
  cancelled: CircleStop,
  skipped: Minus,
  stale: Minus,
  idle: Minus,
  // A pause, not an hourglass: a gate is not slow, it is stopped, and the one
  // thing that will move it is a person. `TamtreeNode`'s tile badge says the
  // same with the same glyph.
  awaiting_human: Pause,
};

const BADGE: Record<string, string> = {
  queued: 'bg-neutral-soft text-ink-2',
  running: 'bg-running-soft text-running-ink',
  succeeded: 'bg-good-soft text-good-ink',
  failed: 'bg-danger-soft text-danger-ink',
  cancelled: 'bg-neutral-soft text-ink-2',
  skipped: 'bg-neutral-soft text-ink-2',
  awaiting_human: 'bg-warn-soft text-warn-ink',
};

export function RunStatusBadge({
  status,
  dense,
  label: override,
}: {
  status: string;
  dense?: boolean;
  /**
   * The word, where the caller knows better than the map does. Only two states
   * need it and both are the detail pane's: `idle` reads *Queued* or *Didn't
   * run* depending on whether the run is over, and `stale` is not a run state
   * at all (see `statusWord`, which is where that decision lives). Everything
   * else must leave this alone — a second word for a state the map already
   * names is the split vocabulary D-V1 closed.
   */
  label?: string;
}) {
  const tint = BADGE[status] ?? 'bg-neutral-soft text-ink-2';
  const label = override ?? RUN_STATUS_WORD[status] ?? status;
  const Icon = RUN_STATUS_ICON[status];
  return (
    <span
      className={cn(
        'inline-flex items-center whitespace-nowrap rounded-full font-semibold',
        // `dense` is the run drawer's scale (see `Table`'s density note): the
        // badge sits in a 12px row beside a 12px tree, and a 14px pill in it is
        // the loudest thing on a surface where status is not the headline.
        dense
          ? 'gap-1 px-1.5 py-0.5 text-xs'
          : /* The design's `.badge` (`tamtreerundetail.html`): a 22px pill of
               11px/700 uppercase on `.04em`, outlined in its own colour.
               **The outline is the point.** The soft fills are 4–6% tints, and
               against the hero's `--band` ground a borderless one is invisible
               — which is why the shipped hero read as the plain word *Done*
               where the design reads as a chip. `border-current` rather than a
               tint per state: one rule, and it cannot drift from the fill.
               `dense` keeps sentence case at its own scale; uppercase tracking
               in a 12px drawer row buys width the drawer has not got. */
            'h-[22px] gap-[5px] border border-current px-2 text-xs font-bold tracking-[0.04em] uppercase',
        tint,
      )}
    >
      {/* `aria-hidden`, always: the word is right there, and an icon that
          announced itself would make every badge read its status twice. */}
      {Icon && (
        <Icon
          aria-hidden
          strokeWidth={2.5}
          className={cn(dense ? 'size-3' : 'size-3.5', status === 'running' && 'animate-spin')}
        />
      )}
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
