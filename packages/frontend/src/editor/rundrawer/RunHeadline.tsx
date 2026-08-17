/**
 * The drawer's one-line answer, in its header: which run, when, how it went,
 * how long it took, and how much came out.
 *
 * `#<short id> · just now · Succeeded · 0.9 s · 5 items out`
 *
 * Every segment is a fact somebody would otherwise have to open the run detail
 * page to get, and together they are the whole of "what happened" for the
 * majority of runs — which is why the drawer is worth having collapsed. Status
 * is a **word and** a colour, never colour alone: a green dot is not a status
 * anyone can name, and 1.4.1 is not the only reason.
 */

import { formatRelativeTime } from '../last-run';
import { itemCount, runDurationLabel, statusWord, type RunOverallStatus } from './run-detail';
import { cn } from '../../lib/utils';

export interface RunHeadlineProps {
  /** The run's short id, already trimmed — `#<short id>`. */
  label: string;
  /** When the run started, ISO. Absent for a run this session started, whose
   *  start the client stamped itself (see `RunProgress.startedAt`). */
  startedIso?: string;
  status: RunOverallStatus;
  runFinished: boolean;
  durationMs?: number;
  /** The run's rolled-up output count, when it was measured. */
  itemsOut?: number;
  now?: number;
}

const STATUS_TONE: Record<string, string> = {
  succeeded: 'text-good-ink',
  failed: 'text-danger-ink',
  running: 'text-running-ink',
  cancelled: 'text-ink-2',
};

export function RunHeadline({
  label,
  startedIso,
  status,
  runFinished,
  durationMs,
  itemsOut,
  now = Date.now(),
}: RunHeadlineProps) {
  return (
    <span className="flex min-w-0 items-center gap-1.5 text-xs text-ink-3">
      <b className="font-semibold text-ink">{label}</b>
      {startedIso && (
        <>
          <Dot />
          <span className="truncate">{formatRelativeTime(startedIso, now)}</span>
        </>
      )}
      <Dot />
      <span className={cn('font-semibold', STATUS_TONE[status] ?? 'text-ink-2')}>
        {statusWord(status, runFinished)}
      </span>
      {durationMs !== undefined && (
        <>
          <Dot />
          <span className="tabular-nums">{runDurationLabel(durationMs)}</span>
        </>
      )}
      {itemsOut !== undefined && (
        <>
          <Dot />
          <span className="truncate tabular-nums">{itemCount(itemsOut)} out</span>
        </>
      )}
    </span>
  );
}

function Dot() {
  return (
    <span aria-hidden className="text-line-2">
      ·
    </span>
  );
}
