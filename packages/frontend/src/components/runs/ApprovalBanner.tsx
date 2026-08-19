/**
 * The parked-run banner: what a `tamtree.approval` gate is asking, and the two
 * buttons that answer it.
 *
 * Extracted from `pages/RunDetailPage.tsx` so the workflow editor's run drawer
 * mounts *this* banner rather than a second one of its own (Bucket 1, D3). The
 * 409 path is why: two reviewers opening the same run is the expected case, not
 * an edge case, and a hand-rolled copy of that handling is where the two
 * surfaces would first disagree.
 *
 * `dense` is the drawer's scale, the precedent `Table dense` and
 * `RunStatusBadge dense` already set — the drawer is a 300px dock sharing space
 * with a canvas, so the banner there is the ask, the note field and the two
 * buttons, and nothing else.
 */

import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';

import { Button, Input } from '../ui';
import { ApiError } from '../../lib/api';
import { postRunDecision } from '../../lib/flows';
import type { PendingApproval } from '../../lib/run-approval';
import { cn } from '../../lib/utils';

export function ApprovalBanner({
  runId,
  pending,
  onAnswered,
  onFocusStep,
  dense,
  className,
}: {
  runId: string;
  pending: PendingApproval;
  onAnswered: () => void;
  /** Show me the step this is parked on — selects the gate's row, and its tile. */
  onFocusStep?: () => void;
  /** The run drawer's scale. */
  dense?: boolean;
  className?: string;
}) {
  const [note, setNote] = useState('');
  const decide = useMutation({
    mutationFn: (decision: 'approve' | 'reject') =>
      postRunDecision(runId, { node_id: pending.nodeId, decision, message: note }),
    onSettled: onAnswered,
  });
  const raced = decide.error instanceof ApiError && decide.error.status === 409;

  return (
    <div
      className={cn(
        'rounded border border-warn-ink/25 bg-warn-soft',
        dense ? 'p-3' : 'p-4.5',
        className,
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className={cn('font-[650] text-warn-ink', dense ? 'text-sm' : 'text-base')}>
            {pending.title}
          </h2>
          <p className={cn('mt-1 text-ink-2', dense ? 'text-xs' : 'text-sm')}>
            {pending.message || 'This run is waiting for you before it goes any further.'}
            {pending.itemsCount !== null && (
              /* A gate holding one item and a gate holding four hundred are
                 different decisions, and the payload has always said which. */
              <span className="text-ink-3">
                {pending.message ? ' ' : ''}
                {pending.itemsCount} item{pending.itemsCount === 1 ? '' : 's'} waiting.
              </span>
            )}
          </p>
          <p className="mt-1 flex items-center gap-2 font-mono text-xs text-ink-3">
            {pending.nodeId}
            {onFocusStep && (
              <button
                type="button"
                className="font-sans underline underline-offset-2 hover:text-ink-2"
                onClick={onFocusStep}
              >
                Show me the step
              </button>
            )}
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <Button
            variant="ghost"
            size="sm"
            disabled={decide.isPending}
            onClick={() => decide.mutate('reject')}
          >
            Reject
          </Button>
          <Button size="sm" disabled={decide.isPending} onClick={() => decide.mutate('approve')}>
            {decide.isPending ? 'Sending…' : 'Approve'}
          </Button>
        </div>
      </div>
      <Input
        className="mt-3"
        aria-label="Note on this decision"
        placeholder="Add a note (optional) — it travels with the decision"
        value={note}
        disabled={decide.isPending}
        onChange={(event) => setNote(event.target.value)}
      />
      {decide.isError && (
        <p className={cn('mt-2 text-danger-ink', dense ? 'text-xs' : 'text-sm')}>
          {raced
            ? 'Someone already answered this — refreshing.'
            : decide.error instanceof Error
              ? decide.error.message
              : 'Couldn’t send that decision.'}
        </p>
      )}
    </div>
  );
}
