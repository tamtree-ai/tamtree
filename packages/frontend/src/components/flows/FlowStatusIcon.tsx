/**
 * A workflow's publish state as one icon, beside `FlowKindIcon` in the /flows
 * table's Name cell. Prasad, 2026-11-21 (round 6): a Status column of
 * "Published" / "Draft" words was wasteful and repeated itself down every row,
 * so the state is a small lettered disc beside the kind icon and the word
 * moves into the tooltip.
 *
 * Each state differs by mark as well as tone, so colour is never the only cue.
 *
 * Same accessibility register as `FlowKindIcon`: `role="img"` with the word
 * as `aria-label` and a native `title`, not a `Tooltip` — that needs a
 * focusable trigger, which would add a tab stop to every row.
 */

import { Clock, X } from 'lucide-react';
import type { ReactNode } from 'react';

import { flowStatus, flowStatusKey } from '../../lib/flow-card';
import type { StudioFlowSummary } from '../../lib/flows';
import { cn } from '../../lib/utils';

/* A soft disc in the state's tone. The resting states carry their initial
   (Prasad, round 6: "D" and "P"); the two attention states carry a glyph, so
   a "P" can never be misread as "Pending". */
const MARK: Record<ReturnType<typeof flowStatusKey>, { mark: ReactNode; className: string }> = {
  draft: { mark: 'D', className: 'bg-neutral-soft text-neutral-ink' },
  published: { mark: 'P', className: 'bg-good-soft text-good-ink' },
  pending_gate: {
    mark: <Clock className="h-2 w-2" strokeWidth={3} aria-hidden />,
    className: 'bg-warn-soft text-warn-ink',
  },
  blocked: {
    mark: <X className="h-2 w-2" strokeWidth={3} aria-hidden />,
    className: 'bg-danger-soft text-danger-ink',
  },
};

export function FlowStatusIcon({
  flow,
  className,
}: {
  flow: StudioFlowSummary;
  className?: string;
}) {
  return (
    <FlowStatusDisc status={flowStatusKey(flow)} label={flowStatus(flow).label} className={className} />
  );
}

/** The disc alone, for a surface that knows the state without a flow summary:
 *  /runs marks which definition a run executed, D for the draft and P for a
 *  published version (Prasad, 2026-11-22: the same icons as /flows). */
export function FlowStatusDisc({
  status,
  label,
  className,
}: {
  status: ReturnType<typeof flowStatusKey>;
  label: string;
  className?: string;
}) {
  const spec = MARK[status];
  return (
    <span
      role="img"
      aria-label={label}
      title={label}
      className={cn(
        'inline-grid h-4 w-4 shrink-0 place-items-center rounded-full',
        'text-[9px] leading-none font-bold',
        // The wash's own edge, as RunStatusMark: a pale disc on a pale row needs one.
        '[box-shadow:inset_0_0_0_1px_color-mix(in_srgb,currentColor_32%,transparent)]',
        spec.className,
        className,
      )}
    >
      <span aria-hidden>{spec.mark}</span>
    </span>
  );
}
