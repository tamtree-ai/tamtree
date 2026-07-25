/**
 * T13 — "What the checks did" (TC-D2): the decision log, ported from
 * `GuardrailsPage.tsx`'s `ActivityFeed`/`FeedRow` (unchanged rendering) so
 * that page can import from here instead of carrying a second copy until
 * T20 deletes it — same move T10 made for `ProtectionRow`/`OrphanRow`.
 *
 * The one real addition (TC-D5): while no judge model is set, every deep
 * check errors on every reply, and a feed that's wall-to-wall yellow
 * "Check errored" rows is the exact problem this subproject exists to fix.
 * So while there's no judge, errored rows are hidden by default behind an
 * explicit "N checks couldn't run — show them" toggle. Once a judge is set,
 * errors are rare and meaningful again, so nothing is hidden.
 */

import { useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router';

import { Button } from '../components/ui/button';
import { EmptyState } from '../components/ui/empty-state';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../components/ui/select';
import { relativeTime } from '../lib/format';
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
import { cn } from '../lib/utils';

const WINDOW_DAYS = 14;

export function ActivityFeed() {
  const [detector, setDetector] = useState('all');
  const [action, setAction] = useState('all');
  const [showErrors, setShowErrors] = useState(false);
  // Shared with SetupBanner/RecentActivity's query key — react-query dedupes.
  const judge = useQuery({ queryKey: ['guardrail-judge-profile'], queryFn: getJudgeProfile });
  const hasJudge = Boolean(judge.data?.profile_name);

  const filters = {
    days: WINDOW_DAYS,
    limit: 20,
    significant: true,
    ...(detector === 'all' ? {} : { detector }),
    ...(action === 'all' ? {} : { action }),
  };

  const events = useInfiniteQuery({
    queryKey: ['guardrail-events', detector, action],
    queryFn: ({ pageParam }) =>
      listGuardrailEvents({ ...filters, cursor: pageParam ?? undefined }),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor,
  });
  const items: GuardrailEvent[] = events.data?.pages.flatMap((page) => page.items) ?? [];

  const hideErrors = !hasJudge && !showErrors;
  const hiddenCount = hideErrors ? items.filter((event) => event.detector_error).length : 0;
  const visible = hideErrors ? items.filter((event) => !event.detector_error) : items;

  return (
    <section>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-[15px] font-semibold text-ink">What the checks did</h2>
          <p className="mt-0.5 text-[12.5px] text-ink-3">
            Real exchanges your checks acted on, most recent first.
          </p>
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

      {events.isLoading && <p className="mt-4 text-sm text-ink-3">Loading…</p>}
      {events.isError && (
        <p className="mt-4 text-sm text-critical-ink">
          Couldn’t load guardrail activity — refresh to try again.
        </p>
      )}

      {events.data && items.length === 0 && (
        <EmptyState
          className="mt-4 px-4 py-10"
          title="Nothing to report."
          detail="Guardrail activity appears here as your agents run."
        />
      )}

      {visible.length > 0 && (
        <div className="mt-4 overflow-hidden rounded border border-hairline bg-surface shadow-card">
          {visible.map((event) => (
            <FeedRow key={event.id} event={event} />
          ))}
        </div>
      )}

      {hideErrors && hiddenCount > 0 && (
        <button
          type="button"
          className="mt-3 text-[12.5px] text-ink-3 hover:text-ink-2"
          onClick={() => setShowErrors(true)}
        >
          … {hiddenCount} {hiddenCount === 1 ? 'check' : 'checks'} couldn’t run — show them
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

function FeedRow({ event }: { event: GuardrailEvent }) {
  const copy = detectorCopy(event.detector);
  return (
    <div className="flex items-start gap-3 border-b border-hairline p-3.5 last:border-b-0">
      <span aria-hidden className="text-[15px] leading-5">
        {copy.icon}
      </span>
      <div className="min-w-0 flex-1">
        <div className="text-[13px] font-medium text-ink">{eventHeadline(event)}</div>
        {/* Detector-authored and it can quote the customer's own words, so it
            renders as text — never as markup. */}
        {event.detail && (
          <p className="mt-0.5 break-words text-[12px] text-ink-3">{event.detail}</p>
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
