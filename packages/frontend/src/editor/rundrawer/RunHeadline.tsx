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
import { itemCount, runDurationLabel, statusWord, type RunOverallStatus } from '../../components/runs/runtree/run-detail';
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
  /**
   * A7 — the published version this run executed, when that is not what the
   * canvas is showing. The canvas is always the *draft*; a run of `v3` ran
   * something else, and once any run can be pinned that gap stops being
   * theoretical: a step in the tree may have no tile, and a tile may not have
   * existed when the run went through. `useRunTree` already handles it
   * correctly and quietly — a row may only claim a canvas selection when its
   * step is on this canvas — so nothing breaks. What was missing was anyone
   * saying it, which is what leaves "why is this step not clickable"
   * unanswered. Undefined for a manual test of the draft (`flow_version === 0`),
   * which *is* what the canvas holds.
   */
  ranOnVersion?: number;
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
  ranOnVersion,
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
      {/* A7. A chip rather than another dotted segment: the rest of this line
          describes the run, and this one sentence is about the *disagreement*
          between the run and what is drawn behind it. Neutral, not a warning —
          nothing is wrong, the reader simply needs to know which of the two
          things on screen the tiles are. */}
      {ranOnVersion !== undefined && (
        <span className="shrink-0 whitespace-nowrap rounded-full bg-surface-2 px-1.5 py-0.5 text-xs font-semibold text-ink-2">
          ran on v{ranOnVersion} · canvas shows the draft
        </span>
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
