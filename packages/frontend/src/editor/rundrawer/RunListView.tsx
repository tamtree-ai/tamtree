/**
 * Every execution of this workflow, newest first — the drawer's list view.
 *
 * **Why a list in here at all**, when `/runs?flow=<id>` already ships a fuller
 * one: leaving the editor to pick a run costs the canvas position, the
 * selection and the build-and-test loop. So this is deliberately *thin* — it
 * reuses `/runs`'s components and vocabulary wholesale and links out to it for
 * everything it does not do (D8).
 *
 * **Drawer density, page components.** D8's reuse is of the components and the
 * vocabulary, not of the page's *scale*: this list shares a 300px drawer with
 * the run view, and the execution tree next door runs 12px type on 26px rows.
 * So every shared part here is asked for at `dense` — one type scale across
 * both halves of the drawer, and `/runs` untouched at its own.
 *
 * **No sort control (D6).** The source is keyset-paginated newest-first; a sort
 * over the one page in hand misrepresents the set, and an honest one needs a
 * server `order` param plus a per-column cursor. `RunsPage.tsx` documents the
 * same trade-off from the other side. Newest-first, and "See all in Runs →" is
 * the escape hatch.
 *
 * **A crew's list is its conversations (A4).** Each row is named by the
 * chat's first message — the same name the Test panel's history list gives it
 * — with its turns, last activity and cost. Picking the row opens its latest
 * turn in the run view; its chevron expands it in place to every turn, oldest
 * first, and picking a turn pins that run exactly as picking a run does — so
 * `?run=` links keep working. "Open conversation" opens the conversation view
 * in a new tab and leaves the canvas where it is. Per-run columns a chat has
 * no single figure for (duration, steps) are not drawn as a column of dashes.
 */

import { ArrowRight, ArrowUp, ChevronRight, CornerDownRight, ExternalLink } from 'lucide-react';
import { Fragment, useState } from 'react';
import { Link } from 'react-router';

import {
  RUN_STATUS_CHOICES,
  RUN_TRUST_CHOICES,
  RUN_WINDOWS,
  RUN_WINDOW_DEFAULT_DAYS,
} from '../../components/runs/run-filters';
import {
  Button,
  EmptyState,
  FilterButton,
  FilterChip,
  FilterRow,
  Pager,
  Table,
  TableSkeleton,
  Td,
  Th,
  Tr,
} from '../../components/ui';
import { RunFailureChip } from '../../components/runs/RunFailureBanner';
import { RunStatusBadge, startedByLabel } from '../../components/runs/RunStatusBadge';
import {
  formatDuration,
  formatRunVersion,
  formatTimestamp,
  formatUsd,
  runDurationMs,
} from '../../lib/format';
import type { StudioConversationGroup, StudioRun, StudioRunGroupItem } from '../../lib/flows';
import { parseRunFailure } from '../../lib/run-errors';
import { matchCountLabel, turnLabel, useConversationTurns } from '../../lib/run-grouping';
import { cn } from '../../lib/utils';
import { shortRunId } from '../use-editor-run';
import { runDetailText, runRowTone } from './run-list';
import { RunRow } from './RunRow';
import type { RunListController } from './useRunList';

export interface RunListViewProps {
  flowId: string;
  list: RunListController;
  /** The run the editor is showing, so its row can say so. */
  pinnedRunId: string | null;
  onSelect: (runId: string) => void;
  /** Whether this workflow has a Run button at all. A crew has none — the
   *  backend 409s a crew test run — so telling its author to press one would
   *  be advice they cannot take. Their runs arrive from chat and triggers, and
   *  land here just the same.
   *
   *  CF4.2: the false branch used to say only *"Every execution of this
   *  workflow lands here"* — true, and useless. It is the one empty state whose
   *  reader has no idea how to stop it being empty, so it now names the route
   *  they do have (the dock's Test panel) instead of only the one they don't.
   *  Phrased as the capability rather than as "the crew", because that is what
   *  this flag is: a workflow that grows a Run button gets the other line. */
  canTestRun?: boolean;
}

/** Both tables are nine columns wide: the run table's, and the crew's
 *  conversation table's (A4). */
const COLUMNS = 9;

export function RunListView({
  flowId,
  list,
  pinnedRunId,
  onSelect,
  canTestRun = false,
}: RunListViewProps) {
  const { filters } = list;
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [expanded, setExpanded] = useState<ReadonlySet<string>>(() => new Set());
  const toggleExpanded = (id: string) =>
    setExpanded((open) => {
      const next = new Set(open);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  const activeCount =
    (filters.status ? 1 : 0) +
    (filters.trust ? 1 : 0) +
    (filters.since !== RUN_WINDOW_DEFAULT_DAYS ? 1 : 0);

  return (
    <div className="flex h-full min-h-0 flex-col">
      {/* B3: the same components, the same vocabulary and the same URL-param
          store `/runs` uses — prefixed here (`?runStatus=`…) so a filtered
          drawer is still a link, and so none of them can collide with `?run=`
          or `?node=`. */}
      <div className="flex h-[30px] shrink-0 flex-wrap items-center gap-1.5 border-b border-line px-2.5">
        <FilterButton
          dense
          open={filtersOpen}
          onToggle={() => setFiltersOpen((open) => !open)}
          count={activeCount}
          controls="editor-run-filters"
        />
        {/* B6: a run that started while you were reading. It is *offered*, not
            inserted — the list does not move under the cursor, and this is the
            honest version of the substitution the editor used to perform
            silently. `role="status"` so it is announced rather than merely
            appearing. */}
        {list.newer.length > 0 && (
          <button
            type="button"
            role="status"
            onClick={list.showNewer}
            className="inline-flex items-center gap-1 rounded-full bg-brand-soft px-2 py-0.5 text-xs font-bold text-brand-ink hover:opacity-80"
          >
            <ArrowUp className="h-3 w-3" aria-hidden />
            {newerLabel(list.newer)}
          </button>
        )}
      </div>

      <FilterRow
        dense
        id="editor-run-filters"
        open={filtersOpen}
        onClear={activeCount > 0 ? filters.clear : undefined}
        className="mt-0 shrink-0 rounded-none border-x-0 border-t-0"
      >
        <FilterChip
          dense
          label={
            RUN_STATUS_CHOICES.find((choice) => choice.value === filters.status)?.label ?? 'Status'
          }
          options={RUN_STATUS_CHOICES}
          selected={filters.status || undefined}
          defaultValue=""
          onSelect={filters.setStatus}
        />
        <FilterChip
          dense
          label={
            RUN_TRUST_CHOICES.find((choice) => choice.value === filters.trust)?.label ?? 'Checks'
          }
          options={RUN_TRUST_CHOICES}
          selected={filters.trust || undefined}
          defaultValue=""
          onSelect={filters.setTrust}
        />
        <FilterChip
          dense
          label={RUN_WINDOWS.find((entry) => entry.days === filters.since)?.label ?? 'Time range'}
          options={RUN_WINDOWS.map((entry) => ({
            value: entry.days === null ? '' : String(entry.days),
            label: entry.label,
          }))}
          selected={filters.since === null ? '' : String(filters.since)}
          // 30 days is the resting window, so the chip only lights when you move it.
          defaultValue={String(RUN_WINDOW_DEFAULT_DAYS)}
          onSelect={filters.setSince}
        />
      </FilterRow>

      <div className="min-h-0 flex-1 overflow-auto">
        {/* An error keeps whatever rows it had. Blanking the table because one
            refetch failed throws away the thing the reader was looking at, and
            they can see for themselves that it has stopped updating. */}
        {list.error && (
          <p className="flex items-center gap-2 border-b border-line bg-danger-soft px-3 py-1.5 text-xs text-danger-ink">
            Couldn’t load this workflow’s runs.
            <Button
              variant="ghost"
              size="sm"
              className="h-[22px] px-2 text-xs font-bold"
              onClick={list.refetch}
            >
              Retry
            </Button>
          </p>
        )}

        {list.loading && <TableSkeleton dense className="m-2.5" rows={5} columns={COLUMNS} />}

        {!list.loading &&
          list.items.length === 0 &&
          !list.hasStaleRows &&
          (filters.active ? (
            /* "Nothing matched" is a different problem from "nothing exists",
               and telling someone to press Run would be wrong advice. */
            <EmptyState
              dense
              className="m-2.5"
              variant="results"
              title={list.grouped ? 'No conversations match these filters.' : 'No runs match these filters.'}
              detail="Try a wider time range, or clear them."
              action={
                <Button size="sm" variant="secondary" onClick={filters.clear}>
                  Clear filters
                </Button>
              }
            />
          ) : (
            <EmptyState
              dense
              className="m-2.5"
              title={list.grouped ? 'No conversations yet.' : 'No runs yet.'}
              detail={
                canTestRun
                  ? 'Press Plan run — every execution of this workflow lands here.'
                  : 'Send a message from the Test panel — every execution of this workflow lands here, along with anything a trigger starts.'
              }
            />
          ))}

        {list.items.length > 0 && !list.grouped && (
          <Table dense aria-label="Runs of this workflow">
            <thead>
              <Tr>
                <Th>Status</Th>
                <Th>Run</Th>
                <Th>Version</Th>
                <Th>Started</Th>
                <Th numeric>Duration</Th>
                <Th numeric>Steps</Th>
                <Th>Started by</Th>
                <Th>Detail</Th>
                <Th aria-label="Open" />
              </Tr>
            </thead>
            <tbody>
              {list.items.map((item) =>
                item.kind === 'run' ? (
                  <RunRow
                    key={item.run.id}
                    run={item.run}
                    pinned={item.run.id === pinnedRunId}
                    onSelect={onSelect}
                  />
                ) : null,
              )}
            </tbody>
          </Table>
        )}

        {list.items.length > 0 && list.grouped && (
          <Table dense aria-label="Conversations of this workflow">
            <thead>
              <Tr>
                <Th>Status</Th>
                <Th>Conversation</Th>
                <Th numeric>Turns</Th>
                <Th>Version</Th>
                <Th>Last active</Th>
                <Th numeric>Cost</Th>
                <Th>Started by</Th>
                <Th>Detail</Th>
                <Th aria-label="Open" />
              </Tr>
            </thead>
            <tbody>
              {list.items.map((item) =>
                item.kind === 'run' ? (
                  /* A run outside any chat — a trigger's, say — is still one
                     row of the crew's list, in the same columns. */
                  <CrewRunRow
                    key={item.run.id}
                    run={item.run}
                    pinned={item.run.id === pinnedRunId}
                    onSelect={onSelect}
                  />
                ) : (
                  <Fragment key={item.conversation.conversation_id}>
                    <ConversationRow
                      group={item.conversation}
                      expanded={expanded.has(item.conversation.conversation_id)}
                      onToggle={() => toggleExpanded(item.conversation.conversation_id)}
                      pinned={item.conversation.latest.id === pinnedRunId}
                      onSelect={onSelect}
                      matchCount={matchCountLabel(item.conversation, {
                        status: filters.status,
                        trustStatus: filters.trust,
                      })}
                    />
                    {expanded.has(item.conversation.conversation_id) && (
                      <ConversationTurns
                        conversationId={item.conversation.conversation_id}
                        pinnedRunId={pinnedRunId}
                        onSelect={onSelect}
                      />
                    )}
                  </Fragment>
                ),
              )}
            </tbody>
          </Table>
        )}
      </div>

      <div className="flex h-[30px] shrink-0 items-center justify-between border-t border-line pl-3">
        {/* D8: everything this list deliberately does not do lives one click
            away, on the page that already does it. */}
        <Link
          to={`/runs?flow=${flowId}`}
          className="inline-flex items-center gap-1 text-xs font-bold text-brand-ink hover:underline"
        >
          See all in Runs
          <ArrowRight className="h-3 w-3" aria-hidden />
        </Link>
        {/* D1: Prev/Next, never numbered pages — the source is keyset and has
            no honest total to page against. */}
        <Pager
          dense
          bare
          onPrev={list.prev}
          onNext={list.next}
          hasPrev={list.hasPrev}
          hasNext={list.hasNext}
          loading={list.isFetching}
        />
      </div>
    </div>
  );
}

/** B6's offer, for a run or a chat that rose above the anchor. */
function newerLabel(newer: StudioRunGroupItem[]): string {
  if (newer.length > 1) return `${newer.length} new runs`;
  const [item] = newer;
  return item.kind === 'run'
    ? `1 new run · #${shortRunId(item.run.id)}`
    : `1 chat updated · #${shortRunId(item.conversation.latest.id)}`;
}

/** A chat's name: its first message, as the Test panel's history list shows
 *  it. A chat with none kept as text still needs something to be called. */
export function conversationName(group: StudioConversationGroup): string {
  return group.title?.trim() || 'Untitled chat';
}

/**
 * A whole chat as one row of the crew's list (A4). The status is the
 * **latest** turn's, and picking the row opens that turn — the one a reader
 * coming back to a chat almost always wants. The chevron is its own button,
 * so expanding to the other turns is never mistaken for opening one. The last
 * cell opens the conversation view in a new tab.
 */
function ConversationRow({
  group,
  expanded,
  onToggle,
  pinned,
  onSelect,
  matchCount,
}: {
  group: StudioConversationGroup;
  expanded: boolean;
  onToggle: () => void;
  /** The latest turn is the run the editor is showing. */
  pinned: boolean;
  onSelect: (runId: string) => void;
  matchCount: string | null;
}) {
  const latest = group.latest;
  const name = conversationName(group);
  const failure = latest.status === 'failed' ? parseRunFailure(latest.error) : null;
  return (
    <Tr
      interactive
      aria-current={pinned ? 'true' : undefined}
      aria-label={`Conversation: ${name}`}
      className={cn(pinned && 'bg-brand-soft-2')}
      onClick={() => onSelect(latest.id)}
      tabIndex={0}
      onKeyDown={(event) => {
        if (event.target !== event.currentTarget) return;
        if (event.key !== 'Enter' && event.key !== ' ') return;
        event.preventDefault();
        onSelect(latest.id);
      }}
    >
      <Td tone={runRowTone(latest.status)}>
        <span className="flex flex-wrap items-center gap-1.5">
          <RunStatusBadge dense status={latest.status} />
          {failure && <RunFailureChip dense failure={failure} />}
        </span>
      </Td>
      <Td className="w-[40%] max-w-0">
        <span className="flex min-w-0 items-center gap-1">
          <button
            type="button"
            aria-expanded={expanded}
            aria-label={expanded ? 'Hide turns' : 'Show turns'}
            title={expanded ? 'Hide turns' : 'Show turns'}
            onClick={(event) => {
              event.stopPropagation();
              onToggle();
            }}
            className="flex shrink-0 items-center justify-center rounded-btn p-0.5 text-ink-3 hover:bg-hover hover:text-ink"
          >
            <ChevronRight
              aria-hidden
              className={cn(
                'h-3.5 w-3.5 transition-transform duration-short ease-standard',
                expanded && 'rotate-90',
              )}
            />
          </button>
          <span title={name} className="truncate font-semibold text-ink">
            {name}
          </span>
        </span>
      </Td>
      <Td numeric className="text-ink-2">
        {group.turns}
      </Td>
      <Td
        className={cn('whitespace-nowrap', latest.flow_version > 0 ? 'text-ink-2' : 'text-ink-3')}
      >
        {formatRunVersion(latest.flow_version)}
      </Td>
      <Td className="whitespace-nowrap text-ink-3">{formatTimestamp(group.last_active_at)}</Td>
      <Td numeric className="whitespace-nowrap text-ink-2">
        {formatUsd(group.total_cost_usd)}
      </Td>
      <Td className="whitespace-nowrap text-ink-2">{startedByLabel(latest)}</Td>
      <Td className="max-w-0">
        {/* Under a filter, why the chat is listed (O1); otherwise whether any
            turn before the latest broke — the latest's status cannot say. */}
        <span className="block truncate text-ink-3">
          {matchCount ??
            (group.failed_turns > 0
              ? `${group.failed_turns} of ${group.turns} turns failed`
              : null)}
        </span>
      </Td>
      <Td numeric className="w-6" onClick={(event) => event.stopPropagation()}>
        <a
          href={`/conversations/${group.conversation_id}`}
          target="_blank"
          rel="noreferrer"
          aria-label="Open conversation"
          title="Open conversation"
          className="ml-auto flex items-center justify-center rounded-btn p-0.5 text-ink-3 hover:bg-hover hover:text-ink"
        >
          <ExternalLink className="h-3.5 w-3.5" aria-hidden />
        </a>
      </Td>
    </Tr>
  );
}

/**
 * One run in the crew's conversation columns: a turn under an expanded chat
 * (indented, marked ⤷), or a run that belongs to no chat. Its own duration and
 * steps go in Detail, since the table has no per-run columns for them.
 */
function CrewRunRow({
  run,
  pinned,
  onSelect,
  turnRow = false,
}: {
  run: StudioRun;
  pinned: boolean;
  onSelect: (runId: string) => void;
  turnRow?: boolean;
}) {
  const turn = turnLabel(run.turn);
  const failure = run.status === 'failed' ? parseRunFailure(run.error) : null;
  const detail = runDetailText(run);
  return (
    <Tr
      interactive
      aria-current={pinned ? 'true' : undefined}
      className={cn(pinned && 'bg-brand-soft-2')}
      onClick={() => onSelect(run.id)}
      tabIndex={0}
      onKeyDown={(event) => {
        if (event.key !== 'Enter' && event.key !== ' ') return;
        event.preventDefault();
        onSelect(run.id);
      }}
    >
      <Td tone={runRowTone(run.status)}>
        <span className="flex flex-wrap items-center gap-1.5">
          <RunStatusBadge dense status={run.status} />
          {failure && <RunFailureChip dense failure={failure} />}
        </span>
      </Td>
      <Td className="whitespace-nowrap text-ink-2">
        <span className={cn('flex items-center gap-1.5', turnRow && 'pl-5')}>
          {turnRow && <CornerDownRight className="h-3 w-3 shrink-0 text-ink-3" aria-hidden />}
          {turn && <span>{turn}</span>}
          <span className="font-mono">#{shortRunId(run.id)}</span>
        </span>
      </Td>
      <Td numeric className="text-ink-3">
        {turnRow ? null : '—'}
      </Td>
      <Td className={cn('whitespace-nowrap', run.flow_version > 0 ? 'text-ink-2' : 'text-ink-3')}>
        {formatRunVersion(run.flow_version)}
      </Td>
      <Td className="whitespace-nowrap text-ink-3">{formatTimestamp(run.created_at)}</Td>
      <Td numeric className="whitespace-nowrap text-ink-3">
        {formatUsd(run.total_cost_usd)}
      </Td>
      <Td className="whitespace-nowrap text-ink-2">{startedByLabel(run)}</Td>
      <Td className="max-w-0">
        <span
          title={detail.step ? `${detail.step} — ${detail.text}` : detail.text}
          className={cn(
            'block truncate',
            detail.tone === 'danger' ? 'text-danger-ink' : 'text-ink-3',
          )}
        >
          <span className="text-ink-3">
            {formatDuration(runDurationMs(run))} · {run.step_count} steps ·{' '}
          </span>
          {detail.step && <span className="font-semibold">{detail.step} — </span>}
          {detail.text}
        </span>
      </Td>
      <Td numeric className="w-6 text-ink-3">
        <ChevronRight className="ml-auto h-3.5 w-3.5" aria-hidden />
      </Td>
    </Tr>
  );
}

/** An expanded chat's turns, oldest first. Picking one pins it, as picking any
 *  run does. */
function ConversationTurns({
  conversationId,
  pinnedRunId,
  onSelect,
}: {
  conversationId: string;
  pinnedRunId: string | null;
  onSelect: (runId: string) => void;
}) {
  const { turns, loading, error, truncated } = useConversationTurns(conversationId);
  const note = loading
    ? 'Loading turns…'
    : error
      ? 'Couldn’t load this chat’s turns.'
      : truncated
        ? 'Showing the latest turns — open the conversation for all of them.'
        : null;
  return (
    <>
      {note && (
        <Tr>
          <Td colSpan={COLUMNS} className={error ? 'text-danger-ink' : 'text-ink-3'}>
            <span className="pl-5">{note}</span>
          </Td>
        </Tr>
      )}
      {turns.map((run) => (
        <CrewRunRow
          key={run.id}
          run={run}
          turnRow
          pinned={run.id === pinnedRunId}
          onSelect={onSelect}
        />
      ))}
    </>
  );
}
