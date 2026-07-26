/**
 * C1 — "Activity log" (was "What the checks did", T13/TC-D2): the decision
 * log, ported from `GuardrailsPage.tsx`'s `ActivityFeed`/`FeedRow` (unchanged
 * rendering) so that page can import from here instead of carrying a second
 * copy until T20 deletes it — same move T10 made for `ProtectionRow`/
 * `OrphanRow`. Renamed and re-described so it can't be mistaken for more
 * configuration: the rules above decide what runs, this is only a record of
 * what they did, and nothing here can be edited.
 *
 * The one real addition (TC-D5): while no judge model is set, every deep
 * check errors on every reply, and a feed that's wall-to-wall yellow
 * "Check errored" rows is the exact problem this subproject exists to fix.
 * So while there's no judge, errored rows are hidden by default behind an
 * explicit "N checks couldn't run — show them" toggle. Once a judge is set,
 * errors are rare and meaningful again, so nothing is hidden.
 *
 * C2 — lazy: the query is gated on the section approaching the viewport
 * (`useInView`), not on page render, so opening /trust never pulls event
 * rows a reader may never scroll to. `Skeleton` rows stand in until then.
 */

import { useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router';

import { Button } from '../components/ui/button';
import { Card } from '../components/ui/card';
import { EmptyState } from '../components/ui/empty-state';
import { IconChip } from '../components/ui/icon-chip';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../components/ui/select';
import { Skeleton } from '../components/ui/skeleton';
import { relativeTime } from '../lib/format';
import { detectorIcon } from '../lib/icons';
import {
  ACTION_DEFAULT,
  ACTION_OPTIONS,
  DETECTOR_ORDER,
  actionOutcome,
  actionTone,
  detectorCopy,
  eventHeadline,
  getJudgeProfile,
  listGuardrailEvents,
  type GuardrailEvent,
} from '../lib/guardrails';
import { useInView } from '../lib/use-in-view';
import { cn } from '../lib/utils';

const DEFAULT_WINDOW_DAYS = 14;
// Matches the mockup's own lazy-load margin — the fetch starts a little
// before the section is actually on screen, not exactly at the edge.
const LAZY_ROOT_MARGIN = '120px';

export interface ActivityFeedProps {
  /** Shares `RecentActivity`'s window (U1) so this feed's default range
   * never disagrees with the hero tiles above. Defaults to the pre-U1
   * fallback for standalone use (e.g. tests). Ignored while `activeWindow`
   * narrows to a specific bucket. */
  days?: number;
  /** Narrows the feed to one timeline bucket's exact window, wired from
   * `RecentActivity`'s chart via `TrustPage` (U1) — clicking a bar answers
   * "what happened then?" instead of being a silent no-op. */
  activeWindow?: { from: string; to: string } | null;
  onClearWindow?: () => void;
}

export function ActivityFeed({ days = DEFAULT_WINDOW_DAYS, activeWindow, onClearWindow }: ActivityFeedProps) {
  const { ref, inView } = useInView<HTMLElement>(LAZY_ROOT_MARGIN);
  const [detector, setDetector] = useState('all');
  const [action, setAction] = useState('all');
  const [showErrors, setShowErrors] = useState(false);
  // Shared with SetupBanner/RecentActivity's query key — react-query dedupes.
  const judge = useQuery({ queryKey: ['guardrail-judge-profile'], queryFn: getJudgeProfile });
  const hasJudge = Boolean(judge.data?.profile_name);

  const filters = {
    ...(activeWindow ? { from: activeWindow.from, to: activeWindow.to } : { days }),
    limit: 20,
    significant: true,
    ...(detector === 'all' ? {} : { detector }),
    ...(action === 'all' ? {} : { action }),
  };

  const events = useInfiniteQuery({
    queryKey: ['guardrail-events', detector, action, days, activeWindow?.from, activeWindow?.to],
    queryFn: ({ pageParam }) =>
      listGuardrailEvents({ ...filters, cursor: pageParam ?? undefined }),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor,
    // C2: nothing is requested until the section is near the viewport.
    enabled: inView,
  });
  const items: GuardrailEvent[] = events.data?.pages.flatMap((page) => page.items) ?? [];

  const errorCount = items.filter((event) => event.detector_error).length;
  const hideErrors = !hasJudge && !showErrors;
  const visible = hideErrors ? items.filter((event) => !event.detector_error) : items;
  // `isLoading` is `isPending && isFetching` (react-query v5) — while the
  // query is merely disabled-and-unfetched (not yet in view) it's neither,
  // so gate the skeleton on `isPending` too or a still-off-screen section
  // would render nothing at all instead of a placeholder.
  const showSkeleton = !inView || events.isPending;

  return (
    <section ref={ref}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-[15px] font-semibold text-ink">Activity log</h2>
          <p className="mt-0.5 text-[12.5px] text-ink-3">
            A record of what actually happened: one line each time a check acted on a real reply, newest
            first. The rules above decide what runs — this is what they did. Nothing here can be edited.
          </p>
          {activeWindow && (
            <p className="mt-1 text-[12px] text-ink-3">
              Narrowed to the period you selected on the chart above.{' '}
              <button type="button" className="text-brand hover:underline" onClick={onClearWindow}>
                Clear
              </button>
            </p>
          )}
        </div>
        <div className="flex gap-2">
          <Select value={detector} onValueChange={setDetector}>
            <SelectTrigger aria-label="Filter by check" className="h-8 w-[150px]">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All checks</SelectItem>
              {DETECTOR_ORDER.map((slug) => (
                <SelectItem key={slug} value={slug}>
                  {detectorCopy(slug).name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Select value={action} onValueChange={setAction}>
            <SelectTrigger aria-label="Filter by outcome" className="h-8 w-[150px]">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All outcomes</SelectItem>
              {/* Every recorded event carries a real action, so the "no
                  override" sentinel is not a filterable outcome. */}
              {ACTION_OPTIONS.filter((option) => option.value !== ACTION_DEFAULT).map((option) => (
                <SelectItem key={option.value} value={option.value}>
                  {option.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      {showSkeleton && <LogSkeleton />}
      {inView && events.isError && (
        <p className="mt-4 text-sm text-critical-ink">
          Couldn’t load guardrail activity — refresh to try again.
        </p>
      )}

      {inView && events.data && items.length === 0 && (
        <EmptyState
          className="mt-4 px-4 py-10"
          title="Nothing to report."
          detail="Guardrail activity appears here as your agents run."
        />
      )}

      {visible.length > 0 && (
        <Card className="mt-4 overflow-hidden">
          {visible.map((event) => (
            <FeedRow key={event.id} event={event} />
          ))}
        </Card>
      )}

      {!hasJudge && errorCount > 0 && (
        <button
          type="button"
          className="mt-3 text-[12.5px] text-ink-3 hover:text-ink-2"
          onClick={() => setShowErrors((shown) => !shown)}
        >
          {showErrors
            ? `Hide ${errorCount} ${errorCount === 1 ? 'check' : 'checks'} that couldn’t run`
            : `… ${errorCount} ${errorCount === 1 ? 'check' : 'checks'} couldn’t run — show them`}
        </button>
      )}

      {events.hasNextPage && (
        <div className="mt-3 flex justify-center">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => void events.fetchNextPage()}
            disabled={events.isFetchingNextPage}
          >
            {events.isFetchingNextPage ? 'Loading…' : 'Load more'}
          </Button>
        </div>
      )}
    </section>
  );
}

// C2: stands in for the log both before it's in view and while its first
// page is in flight — widths match the mockup's own placeholder rows.
const SKELETON_ROW_WIDTHS = ['w-[44%]', 'w-[64%]', 'w-[38%]', 'w-[56%]', 'w-[48%]'];

function LogSkeleton() {
  return (
    <Card className="mt-4 p-4">
      {SKELETON_ROW_WIDTHS.map((width, index) => (
        <Skeleton key={width} className={cn('h-3.5', width, index > 0 && 'mt-2.5')} />
      ))}
    </Card>
  );
}

function FeedRow({ event }: { event: GuardrailEvent }) {
  return (
    <div className="flex items-start gap-3 border-b border-hairline p-3.5 last:border-b-0">
      <IconChip icon={detectorIcon(event.detector)} />
      <div className="min-w-0 flex-1">
        <div className="text-[13px] font-medium text-ink">{eventHeadline(event)}</div>
        {/* Detector-authored and it can quote the customer's own words, so it
            renders as text — never as markup. `detector_error` details are a
            raw exception string from the SDK (e.g. "detector error
            (RuntimeError): …") and must never reach the UI verbatim (U2). */}
        {event.detector_error ? (
          <p className="mt-0.5 break-words text-[12px] text-ink-3">
            {event.action === 'block'
              ? 'The reply was held back while this check is being fixed.'
              : 'The reply went out unchecked while this check is being fixed.'}
          </p>
        ) : (
          event.detail && <p className="mt-0.5 break-words text-[12px] text-ink-3">{event.detail}</p>
        )}
        <div className="mt-1 flex flex-wrap items-center gap-2 text-[11.5px] text-ink-3">
          <span>{relativeTime(event.created_at)}</span>
          {event.run_id && (
            <Link to={`/runs/${event.run_id}`} className="text-brand hover:underline">
              View run
            </Link>
          )}
        </div>
      </div>
      <span
        className={cn(
          'shrink-0 rounded-full px-2 py-0.5 text-[11.5px] font-medium',
          actionTone(event),
        )}
      >
        {event.detector_error ? 'Check errored' : actionOutcome(event.action)}
      </span>
    </div>
  );
}
