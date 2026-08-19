/**
 * The header's run readout — and, since A4, **the editor's attribution for
 * whichever run it is showing**.
 *
 * It used to describe only the run this browser session started, because that
 * was the only run the editor could name. Now any run can be pinned (`?run=`),
 * and the drawer that would otherwise say which one can be collapsed while the
 * canvas stays painted — so the toolbar has to carry it. That makes this the
 * one place on screen that always answers "which execution am I looking at":
 *
 * `#<short id> · Failed · Manual test · 3h ago` — plus a `Latest` tag when it
 * is the flow's newest run, and, in the menu, the way to the run page and the
 * way back to build mode.
 *
 * The rail keeps carrying only bounded facts: elapsed time, step count, the
 * error message and the actions live in the menu, so a long failure message
 * cannot shove Save / Publish off the bar.
 *
 * While a run is in flight the chip stays a live ticker (`#<short id> · 12s ·
 * 3 of 5 steps`) — that number is the one thing worth watching, and there is
 * nothing extra to hide.
 */

import {
  ChevronDown,
  CircleCheck,
  CircleDashed,
  CirclePause,
  CircleStop,
  CircleX,
  ExternalLink,
  LoaderCircle,
  X,
} from 'lucide-react';
import { useEffect, useState, type ComponentType } from 'react';
import { useNavigate } from 'react-router';

import { RUN_STATUS_WORD, startedByLabel } from '../components/runs/RunStatusBadge';
import { Button, Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger, Tooltip } from '../components/ui';
import type { StudioRun } from '../lib/flows';
import { cn } from '../lib/utils';
import { formatRelativeTime } from './last-run';
import { runSummary } from './run-progress';
import type { RunProgress } from './run';
import { shortRunId } from './use-editor-run';

/* Keyed by string rather than by `RunProgress['status']`: the stream knows four
   statuses, but a *pinned* run is described by its record, and §6.2 has six —
   `queued` and `awaiting_human` are states a run this session did not start can
   perfectly well be sitting in. The words are `RunStatusBadge`'s, so the
   editor and the runs list call the same state the same thing. */
const CHIP: Record<string, string> = {
  queued: 'bg-surface-2 text-ink-2',
  running: 'bg-running-soft text-running-ink',
  awaiting_human: 'bg-warn-soft text-warn-ink',
  succeeded: 'bg-good-soft text-good-ink',
  failed: 'bg-danger-soft text-danger-ink',
  // Neutral, not danger: a stopped run is not a fault — see `run.ts`'s
  // `run_complete` reducer.
  cancelled: 'bg-surface-2 text-ink-2',
};

const HEADLINE_INK: Record<string, string> = {
  queued: 'text-ink-2',
  running: 'text-running-ink',
  awaiting_human: 'text-warn-ink',
  succeeded: 'text-good-ink',
  failed: 'text-danger-ink',
  cancelled: 'text-ink-2',
};

const ICON: Record<string, ComponentType<{ className?: string }>> = {
  queued: CircleDashed,
  running: LoaderCircle,
  awaiting_human: CirclePause,
  succeeded: CircleCheck,
  failed: CircleX,
  cancelled: CircleStop,
};

/** What a run with no live stream is called. `RunStatusBadge`'s copy — and now
 *  literally its map (D-V1), because a second copy is how the chip came to say
 *  *Succeeded* about the run the page beside it called *Done*. */
const STATUS_WORD = RUN_STATUS_WORD;

export interface RunChipProps {
  /** The live run — handed in only while it *is* the pinned one, so the ticker
   *  can never describe an execution the canvas is not showing. */
  progress?: RunProgress | null;
  /**
   * A4: the pinned run's record. This is what lets the chip name a run this
   * session did not start — one opened from a link, or picked out of the run
   * list — including its trigger and when it went.
   */
  run?: StudioRun | null;
  /** A4: the pinned run is the flow's newest. Worth a tag because it answers
   *  the question a reader of an *older* run is about to ask. */
  isLatest?: boolean;
  /** A4: stop showing this run — back to build mode. Omitted where there is
   *  nothing pinned to clear. */
  onClear?: () => void;
  /** POST …/test-run itself failed, so there is no run to summarise. */
  triggerError?: string | null;
}

/**
 * E5: how far along, as a length rather than a fraction to divide.
 *
 * It advances by **completed steps** and never by elapsed time — the rule
 * `run-progress.ts` exists to enforce — so on a failed run it stops exactly
 * where the run stopped, which is itself the information.
 *
 * `currentColor` throughout: the chip is already coloured by status, and a bar
 * with a palette of its own would be a second, quieter opinion about how the
 * run went. `aria-hidden` because the count it draws is printed in words
 * beside it — the canvas hairline (`RunProgressBar`) is the one element that
 * carries the `progressbar` role, and two of them would have a screen reader
 * announce the same run twice.
 */
function ChipProgress({ fraction, className }: { fraction: number; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn(
        'absolute inset-x-0 bottom-0 h-[2px] overflow-hidden bg-[color-mix(in_srgb,currentColor_16%,transparent)]',
        className,
      )}
    >
      <span
        className="block h-full bg-current opacity-70 transition-[width] duration-moderate ease-standard"
        style={{ width: `${Math.round(fraction * 100)}%` }}
      />
    </span>
  );
}

export function RunChip({ progress, run, isLatest, onClear, triggerError }: RunChipProps) {
  const navigate = useNavigate();
  const running = progress?.status === 'running';
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    if (!running) return;
    // One second is the resolution the label is formatted at, so anything
    // faster is work nobody can see.
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [running]);

  if (!progress && !run && !triggerError) return null;

  /* The stream when there is one — it is ahead of any fetch — and the record
     otherwise. `failed` is the last resort, and it is reached only by a
     trigger error, where the POST itself is what failed. */
  const status: string = progress?.status ?? run?.status ?? 'failed';
  const summary = progress
    ? runSummary(progress, progress.totalSteps, progress.startedAt, now)
    : null;
  // `runSummary` is the richer answer where it exists — "Failed at \"enrich\""
  // rather than "Failed" — so the record's plain word is the fallback, not the
  // other way round.
  const headline = summary?.headline ?? (run ? (STATUS_WORD[status] ?? status) : 'Run failed');
  const error = progress?.error ?? triggerError ?? null;
  const Icon = ICON[status] ?? CircleX;
  const tone = CHIP[status] ?? 'bg-surface-2 text-ink-2';
  const runId = progress?.runId ?? run?.id ?? null;
  const label = runId ? `#${shortRunId(runId)}` : null;
  /* Who started it and when — only the record can say, so a session run shows
     it as soon as its record lands and not before. `created_at`, not
     `started_at`: a queued run has not started, and "queued 3h ago" is the
     fact a reader of one wants. */
  const attribution = run ? `${startedByLabel(run)} · ${formatRelativeTime(run.created_at, now)}` : null;

  /* A7: the stream has been gone long enough to say so (10s — `useRunStream`
     debounces it). Everything on screen is now the last thing we were told
     rather than the current state of the run, and this is the only place that
     difference can be stated. The run itself is unaffected — it is our view
     that stopped, which is why this is not a run status and the copy says
     "Reconnecting" rather than anything about the run having stopped. */
  const lost = status === 'running' && progress?.connection === 'lost';

  if (status === 'running' && summary) {
    return (
      <span
        role="status"
        title={
          lost
            ? 'The live connection dropped. This is the last progress we received — the run itself is still going.'
            : undefined
        }
        className={cn(
          'relative inline-flex h-7 shrink-0 items-center gap-1 overflow-hidden rounded-btn border border-line-2 px-2 text-sm font-semibold tabular-nums',
          lost ? 'bg-warn-soft text-warn-ink' : tone,
        )}
      >
        {/* The spinner stops. A spinning icon over a frozen number is the
            precise shape of "stale state shown as current". */}
        <Icon className={cn('h-3.5 w-3.5', !lost && 'animate-spin')} aria-hidden />
        {/* A4: even mid-run the chip names the execution. It is the same
            sentence at rest and in flight — "which run" is not a question that
            waits for the run to end. */}
        {label && <span className="font-semibold">{`${label} · `}</span>}
        {lost ? `Reconnecting · ${summary.label}` : summary.label}
        <ChipProgress fraction={summary.fraction} />
      </span>
    );
  }

  const detailsTo = runId ? `/runs/${runId}` : null;

  return (
    <div className="flex shrink-0 items-center">
      <span
        role="status"
        className={cn(
          'inline-flex h-7 max-w-[46ch] items-center gap-1 rounded-btn rounded-r-none border border-line-2 px-2 text-sm font-semibold',
          tone,
        )}
      >
        <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden />
        {label && <span className="shrink-0">{`${label} · `}</span>}
        {/* Truncated rather than allowed to grow: `runSummary` names the step a
            run failed at, and a step can be named anything at all. */}
        <span className="truncate">{headline}</span>
        {attribution && (
          <span className="shrink-0 font-normal opacity-80">{` · ${attribution}`}</span>
        )}
        {/* A4: the tag answers the question a reader of an older run is about
            to ask. Its absence is information too, which is why the run list
            (Phase B) is the thing it points at. */}
        {isLatest && (
          <span className="shrink-0 rounded-full bg-surface px-1.5 text-xs font-semibold text-ink-3">
            Latest
          </span>
        )}
      </span>
      <Menu>
        <Tooltip content={'Run details'}>
          <MenuTrigger asChild>
            <Button
              variant="secondary"
              size="sm"
              aria-label="Run details"
              className={cn('-ml-px rounded-l-none px-1.5', tone)}
            >
              <ChevronDown className="h-3.5 w-3.5" aria-hidden />
            </Button>
          </MenuTrigger>
        </Tooltip>
        <MenuContent className="min-w-[240px]" align="end">
          <div className="px-4 py-2">
            <div className={cn('text-sm font-semibold', HEADLINE_INK[status])}>{headline}</div>
            {summary && (
              <>
                <p className="mt-0.5 text-xs leading-snug text-ink-3 tabular-nums">{summary.detail}</p>
                {/* E5: the same fraction as a length. `2 of 5` has to be read
                    and divided; a bar that stops two-fifths along has already
                    been. It is deliberately under the *facts* line rather than
                    the headline — it measures the count printed directly above
                    it. */}
                <ChipProgress
                  fraction={summary.fraction}
                  className={cn('relative mt-2 block h-1 rounded-full', HEADLINE_INK[status])}
                />
              </>
            )}
            {error && (
              <p className="mt-1.5 text-sm leading-snug text-danger-ink">{error}</p>
            )}
          </div>
          {(detailsTo || onClear) && <MenuSeparator />}
          {detailsTo && (
            <MenuItem
              icon={<ExternalLink className="h-4 w-4" aria-hidden />}
              onSelect={() => navigate(detailsTo)}
            >
              View details
            </MenuItem>
          )}
          {/* A4: the way back to build mode. It belongs beside "View details"
              because the two are the only things you can do *about* a run you
              are looking at — keep reading it elsewhere, or stop. */}
          {onClear && (
            <MenuItem icon={<X className="h-4 w-4" />} onSelect={onClear}>
              Stop showing this run
            </MenuItem>
          )}
        </MenuContent>
      </Menu>
    </div>
  );
}

