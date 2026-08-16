/**
 * The header's run readout. The rail shows a short status (`Run failed`,
 * `Run succeeded`) plus a version-style ▾; elapsed time, step count, the
 * error, and "View details" live in the menu so a long message cannot shove
 * Save / Publish off the bar.
 *
 * While a run is in flight the chip stays a live ticker (`12s · 3 of 5
 * steps`) — that number is the one thing worth watching, and there is
 * nothing extra to hide.
 */

import { ChevronDown, CircleCheck, CircleStop, CircleX, LoaderCircle } from 'lucide-react';
import { useEffect, useState, type ComponentType } from 'react';
import { useNavigate } from 'react-router';

import { Button, Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger } from '../components/ui';
import { cn } from '../lib/utils';
import { runSummary } from './run-progress';
import type { RunProgress } from './run';

const CHIP: Record<RunProgress['status'], string> = {
  running: 'bg-running-soft text-running-ink',
  succeeded: 'bg-good-soft text-good-ink',
  failed: 'bg-danger-soft text-danger-ink',
  // Neutral, not danger: a stopped run is not a fault — see `run.ts`'s
  // `run_complete` reducer.
  cancelled: 'bg-surface-2 text-ink-2',
};

const HEADLINE_INK: Record<RunProgress['status'], string> = {
  running: 'text-running-ink',
  succeeded: 'text-good-ink',
  failed: 'text-danger-ink',
  cancelled: 'text-ink-2',
};

const ICON: Record<RunProgress['status'], ComponentType<{ className?: string }>> = {
  running: LoaderCircle,
  succeeded: CircleCheck,
  failed: CircleX,
  cancelled: CircleStop,
};

export interface RunChipProps {
  progress?: RunProgress | null;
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

export function RunChip({ progress, triggerError }: RunChipProps) {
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

  if (!progress && !triggerError) return null;

  const status: RunProgress['status'] = progress?.status ?? 'failed';
  const summary = progress
    ? runSummary(progress, progress.totalSteps, progress.startedAt, now)
    : null;
  const headline = summary?.headline ?? 'Run failed';
  const error = progress?.error ?? triggerError ?? null;
  const Icon = ICON[status];
  const tone = CHIP[status];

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
        {lost ? `Reconnecting · ${summary.label}` : summary.label}
        <ChipProgress fraction={summary.fraction} />
      </span>
    );
  }

  const detailsTo = progress ? `/runs/${progress.runId}` : null;

  return (
    <div className="flex shrink-0 items-center">
      <span
        role="status"
        className={cn(
          'inline-flex h-7 items-center gap-1 rounded-btn rounded-r-none border border-line-2 px-2 text-sm font-semibold',
          tone,
        )}
      >
        <Icon className="h-3.5 w-3.5" aria-hidden />
        {headline}
      </span>
      <Menu>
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
          {detailsTo && (
            <>
              <MenuSeparator />
              <MenuItem onSelect={() => navigate(detailsTo)}>View details</MenuItem>
            </>
          )}
        </MenuContent>
      </Menu>
    </div>
  );
}
