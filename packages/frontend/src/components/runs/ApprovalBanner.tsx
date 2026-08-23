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
import { humaniseNodeId } from './runtree/run-tree';
import { noticeBox } from '../ui';
import { cn } from '../../lib/utils';

export function ApprovalBanner({
  runId,
  pending,
  onAnswered,
  onFocusStep,
  dense,
  stepName,
  className,
}: {
  runId: string;
  pending: PendingApproval;
  onAnswered: () => void;
  /** Show me the step this is parked on — selects the gate's row, and its tile. */
  onFocusStep?: () => void;
  /** The run drawer's scale. */
  dense?: boolean;
  /**
   * What the gate is *called* — `Approve refund`, not `approve_refund`. The
   * design's identity line reads `Approve refund · 3 items waiting`; only a
   * caller holding the run tree can name the step, so this falls back to
   * humanising the node id. Same prop, same fallback, same reason as
   * `RunFailureBanner.stepName`.
   */
  stepName?: string;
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
      /* `.banner.approval` — the shared box (`--warn-ink` at 30%, this
         banner's measured value and now every callout's), `padding:16px 18px`. */
      className={cn(
        'rounded border',
        noticeBox('warn'),
        dense ? 'p-3' : 'px-[18px] py-4',
        className,
      )}
    >
      <div className={cn('flex flex-wrap items-start', dense ? 'gap-2' : 'gap-3')}>
        <div className="min-w-0 flex-[1_1_380px]">
          <h2 className={cn('font-[650] text-warn-ink', dense ? 'text-base' : 'text-lg')}>
            {pending.title}
          </h2>
          <p className={cn('mt-1 text-ink-2', dense ? 'text-sm' : 'text-base')}>
            {pending.message || 'This run is waiting for you before it goes any further.'}
          </p>
          {/* `.ident` — the step by the name it has in the workflow, and what
              it is holding. It printed the raw `node_id` and pushed the count
              into the paragraph above: the one line whose job is to say *where*
              and *how much* was saying neither in the design's words. */}
          <p className={cn('mt-1.5 flex flex-wrap items-center gap-2 font-mono text-ink-3', dense ? 'text-xs' : 'text-sm')}>
            <span>
              {stepName || humaniseNodeId(pending.nodeId)}
              {/* A gate holding one item and a gate holding four hundred are
                  different decisions, and the payload has always said which. */}
              {pending.itemsCount !== null && (
                <> · {pending.itemsCount} item{pending.itemsCount === 1 ? '' : 's'} waiting</>
              )}
            </span>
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
        {/* `.acts` — the design's two answers, and they are answers rather than
            verbs: a reader deciding on a refund is being asked a question, and
            "Reject" beside "Approve" reads as a pair of controls. Both are real
            bordered buttons at the design's `.btn` height; the reject was a
            `ghost`, which is the shape the product uses for *dismiss*. */}
        <div className={cn('flex shrink-0 items-center', dense ? 'ml-auto gap-1.5' : 'ml-auto gap-2')}>
          <Button
            variant="secondary"
            size={dense ? 'sm' : 'md'}
            disabled={decide.isPending}
            onClick={() => decide.mutate('reject')}
          >
            No, reject
          </Button>
          <Button
            size={dense ? 'sm' : 'md'}
            disabled={decide.isPending}
            onClick={() => decide.mutate('approve')}
          >
            {decide.isPending ? 'Sending…' : 'Yes, approve'}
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
        <p className={cn('mt-2 text-danger-ink', dense ? 'text-sm' : 'text-base')}>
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
