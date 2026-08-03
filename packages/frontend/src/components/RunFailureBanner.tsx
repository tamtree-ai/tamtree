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

import { cn } from '../lib/utils';
import type { RunErrorDetails } from '../lib/flows';
import { failureCopy, type RunFailure } from '../lib/run-errors';

const TONE = {
  warning: {
    box: 'border-warning-ink/35 bg-warning-soft',
    title: 'text-warning-ink',
    body: 'text-ink-2',
  },
  critical: {
    box: 'border-critical-ink/35 bg-critical-soft',
    title: 'text-critical-ink',
    body: 'text-ink-2',
  },
} as const;

export function RunFailureBanner({
  failure,
  flowId,
  details,
}: {
  failure: RunFailure;
  /** Enables the "Open the step" link — omit where there is no canvas to open. */
  flowId?: string;
  /**
   * D-E8: the operator's capture, when the deployment serves it. The decision
   * to show a traceback was made by whoever set `TAMTREE_SHOW_ERROR_DETAILS`;
   * this component's only job is that it stays collapsed, so the sanitized
   * banner is still what a reader meets first.
   */
  details?: RunErrorDetails | null;
}) {
  const copy = failureCopy(failure);
  const tone = TONE[copy.tone];
  return (
    <div
      role="alert"
      data-testid="run-failure-banner"
      data-category={failure.category}
      className={cn('mt-6 rounded border px-4.5 py-3.5', tone.box)}
    >
      <h2 className={cn('text-[14.5px] font-[650]', tone.title)}>{copy.title}</h2>
      <p className={cn('mt-1 text-[13px]', tone.body)}>{copy.lead}</p>
      {/* Shown only where the worker's own sentence is domain language the
          tenant can act on — never for a platform fault, whose message is the
          fixed template and repeats the ref below. */}
      {copy.showMessage && (
        <p className="mt-2 text-[13px] text-ink" data-testid="run-failure-message">
          {failure.message}
        </p>
      )}
      <div className="mt-2.5 flex flex-wrap items-center gap-3 text-[12.5px]">
        {failure.ref && (
          <span className="text-ink-3">
            Reference{' '}
            {/* Selectable on its own: this is what gets pasted into a support
                ticket, and a ref half-copied out of a sentence is worse than
                none. */}
            <span className="select-all font-mono text-[12px] text-ink-2">{failure.ref}</span>
          </span>
        )}
        {flowId && failure.nodeId && (
          <Link
            to={`/flows/${flowId}/edit?node=${encodeURIComponent(failure.nodeId)}`}
            className="font-semibold text-brand hover:underline"
          >
            Open the step that failed
          </Link>
        )}
        <span className="font-mono text-[12px] text-ink-3">{failure.code}</span>
      </div>
      {details && <TechnicalDetails details={details} />}
    </div>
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
function TechnicalDetails({ details }: { details: RunErrorDetails }) {
  return (
    <details className="mt-3 border-t border-hairline-2 pt-2.5" data-testid="run-failure-details">
      <summary className="cursor-pointer text-[12.5px] font-semibold text-ink-2">
        Technical details
      </summary>
      <dl className="mt-2 grid grid-cols-[max-content_1fr] gap-x-3 gap-y-1 text-[12px]">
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
      <p className="mt-2 font-mono text-[12px] break-words text-ink-2">{details.message}</p>
      <pre className="mt-2 max-h-96 overflow-auto rounded bg-surface-2 p-3 font-mono text-[11.5px] leading-relaxed text-ink-2">
        {details.traceback}
      </pre>
    </details>
  );
}

/**
 * The runs-list chip: one word of blame beside a failed row, so a page of
 * history separates "my config is broken" from "the platform had a bad day"
 * without opening anything.
 */
export function RunFailureChip({ failure }: { failure: RunFailure }) {
  const copy = failureCopy(failure);
  return (
    <span
      title={failure.code}
      data-testid="run-failure-chip"
      className={cn(
        'inline-flex items-center whitespace-nowrap rounded-full px-2 py-0.5 text-[12px] font-semibold',
        copy.tone === 'warning' ? 'bg-warning-soft text-warning-ink' : 'bg-neutral-soft text-ink-2',
      )}
    >
      {copy.chip}
    </span>
  );
}
