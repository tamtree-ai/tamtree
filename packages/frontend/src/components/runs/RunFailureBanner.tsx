/**
 * T3.2: the failure banner on a run — blame first, then what to do about it.
 *
 * The old surface for a failed run was a per-step error string, which put the
 * tenant in the position of deciding whether "column at.allow_autonomous does
 * not exist" was something they had misconfigured. It never was. The worker
 * now classifies every failure, and this banner turns that classification into
 * the two sentences a reader actually needs: whose problem this is, and their
 * next move.
 *
 * Copy lives in `lib/run-errors` (one map, keyed by category), so a new
 * taxonomy code renders correctly the day the worker starts emitting it.
 */

import { Link } from 'react-router';

import { LogBlock } from '../ui';
import { cn } from '../../lib/utils';
import type { RunErrorDetails } from '../../lib/flows';
import { failureCopy, type RunFailure } from '../../lib/run-errors';

const TONE = {
  warn: {
    box: 'border-warn-ink/35 bg-warn-soft',
    title: 'text-warn-ink',
    body: 'text-ink-2',
  },
  danger: {
    box: 'border-danger-ink/35 bg-danger-soft',
    title: 'text-danger-ink',
    body: 'text-ink-2',
  },
} as const;

export function RunFailureBanner({
  failure,
  flowId,
  runId,
  details,
  inputItems,
  onFocusStep,
  dense,
}: {
  failure: RunFailure;
  /** Enables the "Open the step" link — omit where there is no canvas to open. */
  flowId?: string;
  /**
   * A5: the run this failure belongs to, threaded onto the "Open the step"
   * link. Without it the link named the right *step* on a canvas painted from
   * whatever had run most recently — so the step that failed in this run could
   * be shown with a green ring from another one, inspector open on it. The one
   * screen the link exists to produce was the one it could get wrong.
   */
  runId?: string;
  /**
   * D-E8: the operator's capture, when the deployment serves it. The decision
   * to show a traceback was made by whoever set `TAMTREE_SHOW_ERROR_DETAILS`;
   * this component's only job is that it stays collapsed, so the sanitized
   * banner is still what a reader meets first.
   */
  details?: RunErrorDetails | null;
  /**
   * T3.2 (loop ramp): how many items the failed step was working through,
   * from that step's own error bag. Undefined for a run that predates the
   * field, or a failure with no step behind it.
   */
  inputItems?: number;
  /**
   * Bucket 4: reveal the failed step *here*, for a surface that already has the
   * canvas — the editor's drawer. Takes precedence over the `flowId` link,
   * because in the editor that link is a navigation to the page you are on: it
   * would rewrite `?node=` under the reader and reload the canvas to show a
   * tile already on screen. `ApprovalBanner.onFocusStep` set this precedent in
   * A3 and this is deliberately the same prop under the same name.
   */
  onFocusStep?: () => void;
  /** The run drawer's scale — the precedent `ApprovalBanner dense` set. */
  dense?: boolean;
}) {
  const copy = failureCopy(failure);
  const tone = TONE[copy.tone];
  return (
    <div
      role="alert"
      data-testid="run-failure-banner"
      data-category={failure.category}
      className={cn('rounded border', dense ? 'px-3 py-2' : 'mt-6 px-6 py-3.5', tone.box)}
    >
      <h2 className={cn('font-[650]', dense ? 'text-sm' : 'text-base', tone.title)}>
        {copy.title}
      </h2>
      <p className={cn('mt-0.5', dense ? 'text-xs' : 'text-sm', tone.body)}>{copy.lead}</p>
      {/* Shown only where the worker's own sentence is domain language the
          tenant can act on — never for a platform fault, whose message is the
          fixed template and repeats the ref below. */}
      {copy.showMessage && (
        <p
          className={cn('text-ink', dense ? 'mt-1 text-xs' : 'mt-2 text-sm')}
          data-testid="run-failure-message"
        >
          {failure.message}
        </p>
      )}
      <BatchLoss inputItems={inputItems} dense={dense} />
      <div
        className={cn(
          'flex flex-wrap items-center',
          dense ? 'mt-1.5 gap-x-3 gap-y-0.5 text-xs' : 'mt-2.5 gap-3 text-sm',
        )}
      >
        {failure.ref && (
          <span className="text-ink-3">
            Reference{' '}
            {/* Selectable on its own: this is what gets pasted into a support
                ticket, and a ref half-copied out of a sentence is worse than
                none. */}
            <span className="select-all font-mono text-ink-2">{failure.ref}</span>
          </span>
        )}
        {/* One affordance, never two: a surface that owns the canvas reveals the
            step in place, and only a surface without one navigates to it. */}
        {failure.nodeId &&
          (onFocusStep ? (
            <button
              type="button"
              className="font-semibold text-brand hover:underline"
              onClick={onFocusStep}
              data-testid="run-failure-focus-step"
            >
              Show me the step that failed
            </button>
          ) : flowId ? (
            <Link
              to={
                `/flows/${flowId}/edit?node=${encodeURIComponent(failure.nodeId)}` +
                (runId ? `&run=${encodeURIComponent(runId)}` : '')
              }
              className="font-semibold text-brand hover:underline"
            >
              Open the step that failed
            </Link>
          ) : null)}
        <span className="font-mono text-ink-3">{failure.code}</span>
      </div>
      {details && <TechnicalDetails details={details} dense={dense} />}
    </div>
  );
}

/**
 * T3.2 (loop ramp): the sentence a many-item failure earns.
 *
 * Every step already runs once per input item, invisibly — and it fails as a
 * whole, so a failure on item 47 of 50 throws away the 46 that worked. That is
 * the moment the implicit item loop stops being enough, and the moment to say
 * so: the reader is looking at the damage and asking what to do differently.
 * Passive — it explains and links, it never offers to restructure the flow.
 *
 * Shown whatever the category, including `platform`. The first draft suppressed
 * it there — that banner's message is "this was not your workflow's fault", and
 * a suggestion to restructure the workflow looked like taking the blame back.
 * Two things settled it the other way. The sentence is about **blast radius**,
 * not fault: it says what would have survived, and that is equally true (and
 * equally worth knowing) when the fault was ours. And the commonest many-item
 * failure of all — a vendor that will not answer — classifies as
 * `platform.unexpected` today, because httpx's `ConnectError` is not Python's
 * builtin `ConnectionError` and so misses `classify`'s `transient.network`
 * arm. Suppressing on `platform` would have hidden this hint from exactly the
 * runs that most need it.
 *
 * It names the editor's "Move into a loop" action rather than linking a docs
 * page, for the plain reason that the action exists and a published docs site
 * does not — and naming the button puts the fix one click from the "Open the
 * step that failed" link directly beneath this sentence.
 *
 * **`dense` keeps the fact and drops the instruction**, and the reason is not
 * only that a 229px dock has no room for three lines of prose (measured: this
 * paragraph alone took the banner from 89px to 126px and left the tree 75px of
 * a six-row run). It is that the instruction says *"select these steps on the
 * canvas"* — and `dense` is only ever the editor's drawer, where the reader is
 * already on that canvas, with that action in reach and the failed tile
 * ringed. The advice is least needed exactly where it costs most. The *fact* is
 * not advice and stays: blast radius is the thing a reader cannot infer from
 * anywhere else on the screen.
 */
function BatchLoss({ inputItems, dense }: { inputItems?: number; dense?: boolean }) {
  if (inputItems === undefined || inputItems < 2) return null;
  return (
    <p
      className={cn('text-ink-2', dense ? 'mt-1 text-xs' : 'mt-2 text-sm')}
      data-testid="run-failure-batch-loss"
    >
      {dense ? (
        <>
          All {inputItems} items were lost — a step fails as a whole, however far through it got.
        </>
      ) : (
        <>
          This step was working through {inputItems} items, and all {inputItems} were lost — a step
          fails as a whole, however far through it got. To keep the ones that worked, select these
          steps on the canvas and choose{' '}
          <strong className="font-semibold">Move into a loop</strong>: they then run once per item,
          and a failure costs one item instead of all {inputItems}.
        </>
      )}
    </p>
  );
}

/**
 * D-E8's "Technical details": the raw capture, one click below the banner.
 *
 * Collapsed by default and last in the box, because the ordering is the point —
 * a deployment that turns this on is saying "the reader here is an operator",
 * not "show everyone a traceback first". `<details>` rather than state: it is
 * one open/closed bit that the browser already knows how to keep.
 */
function TechnicalDetails({ details, dense }: { details: RunErrorDetails; dense?: boolean }) {
  const size = dense ? 'text-xs' : 'text-sm';
  return (
    <details
      className={cn('border-t border-line-2', dense ? 'mt-2 pt-1.5' : 'mt-3 pt-2.5')}
      data-testid="run-failure-details"
    >
      <summary className={cn('cursor-pointer font-semibold text-ink-2', size)}>
        Technical details
      </summary>
      <dl className={cn('mt-2 grid grid-cols-[max-content_1fr] gap-x-3 gap-y-1', size)}>
        <dt className="text-ink-3">Exception</dt>
        <dd className="font-mono text-ink-2">{details.exception_class}</dd>
        {details.activity && (
          <>
            <dt className="text-ink-3">Activity</dt>
            <dd className="font-mono text-ink-2">{details.activity}</dd>
          </>
        )}
        <dt className="text-ink-3">Attempt</dt>
        <dd className="text-ink-2">{details.attempt}</dd>
        <dt className="text-ink-3">Captured</dt>
        <dd className="text-ink-2">{details.captured_at}</dd>
      </dl>
      <p className={cn('mt-2 font-mono break-words text-ink-2', size)}>{details.message}</p>
      <LogBlock wrap className={cn('mt-2 overflow-auto', dense ? 'max-h-56' : 'max-h-96')}>
        {details.traceback}
      </LogBlock>
    </details>
  );
}

/**
 * The runs-list chip: one word of blame beside a failed row, so a page of
 * history separates "my config is broken" from "the platform had a bad day"
 * without opening anything.
 */
export function RunFailureChip({ failure, dense }: { failure: RunFailure; dense?: boolean }) {
  const copy = failureCopy(failure);
  return (
    <span
      title={failure.code}
      data-testid="run-failure-chip"
      className={cn(
        'inline-flex items-center whitespace-nowrap rounded-full py-0.5 font-semibold',
        // Sized with the badge it rides beside — see `RunStatusBadge`.
        dense ? 'px-1.5 text-xs' : 'px-2 text-sm',
        copy.tone === 'warn' ? 'bg-warn-soft text-warn-ink' : 'bg-neutral-soft text-ink-2',
      )}
    >
      {copy.chip}
    </span>
  );
}
