/**
 * Every execution of this workflow, newest first — the drawer's list view.
 *
 * **Why a list in here at all**, when `/runs?flow=<id>` already ships a fuller
 * one: leaving the editor to pick a run costs the canvas position, the
 * selection and the build-and-test loop. So this is deliberately *thin* — it
 * reuses `/runs`'s components and vocabulary wholesale and links out to it for
 * everything it does not do (D8).
 *
 * **No sort control (D6).** The source is keyset-paginated newest-first; a sort
 * over the one page in hand misrepresents the set, and an honest one needs a
 * server `order` param plus a per-column cursor. `RunsPage.tsx` documents the
 * same trade-off from the other side. Newest-first, and "See all in Runs →" is
 * the escape hatch.
 */

import { ArrowRight, ArrowUp } from 'lucide-react';
import { useState } from 'react';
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
  Th,
  Tr,
} from '../../components/ui';
import type { StudioRun } from '../../lib/flows';
import { shortRunId } from '../use-editor-run';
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
   *  land here just the same. */
  canTestRun?: boolean;
}

const COLUMNS = 8;

export function RunListView({
  flowId,
  list,
  pinnedRunId,
  onSelect,
  canTestRun = false,
}: RunListViewProps) {
  const { filters } = list;
  const [filtersOpen, setFiltersOpen] = useState(false);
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
      <div className="flex shrink-0 flex-wrap items-center gap-2 border-b border-line px-3 py-2">
        <FilterButton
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
            className="inline-flex items-center gap-1 rounded-full bg-brand-soft px-2 py-0.5 text-sm font-semibold text-brand-ink hover:opacity-80"
          >
            <ArrowUp className="h-3.5 w-3.5" aria-hidden />
            {list.newer.length === 1
              ? `1 new run · #${shortRunId(list.newer[0].id)}`
              : `${list.newer.length} new runs`}
          </button>
        )}
      </div>

      <FilterRow
        id="editor-run-filters"
        open={filtersOpen}
        onClear={activeCount > 0 ? filters.clear : undefined}
        className="mt-0 shrink-0 rounded-none border-x-0 border-t-0"
      >
        <FilterChip
          label={
            RUN_STATUS_CHOICES.find((choice) => choice.value === filters.status)?.label ?? 'Status'
          }
          options={RUN_STATUS_CHOICES}
          selected={filters.status || undefined}
          defaultValue=""
          onSelect={filters.setStatus}
        />
        <FilterChip
          label={
            RUN_TRUST_CHOICES.find((choice) => choice.value === filters.trust)?.label ?? 'Checks'
          }
          options={RUN_TRUST_CHOICES}
          selected={filters.trust || undefined}
          defaultValue=""
          onSelect={filters.setTrust}
        />
        <FilterChip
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
          <p className="flex items-center gap-3 border-b border-line bg-danger-soft px-4 py-2 text-sm text-danger-ink">
            Couldn’t load this workflow’s runs.
            <Button variant="ghost" size="sm" onClick={list.refetch}>
              Retry
            </Button>
          </p>
        )}

        {list.loading && <TableSkeleton className="m-3" rows={5} columns={COLUMNS} />}

        {!list.loading &&
          list.items.length === 0 &&
          !list.hasStaleRows &&
          (filters.active ? (
            /* "Nothing matched" is a different problem from "nothing exists",
               and telling someone to press Run would be wrong advice. */
            <EmptyState
              className="m-3"
              variant="results"
              title="No runs match these filters."
              detail="Try a wider time range, or clear them."
              action={
                <Button className="mt-4" variant="secondary" onClick={filters.clear}>
                  Clear filters
                </Button>
              }
            />
          ) : (
            <EmptyState
              className="m-3"
              title="No runs yet."
              detail={
                canTestRun
                  ? 'Press Run — every execution of this workflow lands here.'
                  : 'Every execution of this workflow lands here.'
              }
            />
          ))}

        {list.items.length > 0 && (
          <Table aria-label="Runs of this workflow">
            <thead>
              <Tr>
                <Th>Status</Th>
                <Th>Run</Th>
                <Th>Started</Th>
                <Th numeric>Duration</Th>
                <Th numeric>Steps</Th>
                <Th>Started by</Th>
                <Th>Detail</Th>
                <Th aria-label="Open" />
              </Tr>
            </thead>
            <tbody>
              {list.items.map((run: StudioRun) => (
                <RunRow
                  key={run.id}
                  run={run}
                  pinned={run.id === pinnedRunId}
                  onSelect={onSelect}
                />
              ))}
            </tbody>
          </Table>
        )}
      </div>

      <div className="flex shrink-0 items-center justify-between border-t border-line pl-4">
        {/* D8: everything this list deliberately does not do lives one click
            away, on the page that already does it. */}
        <Link
          to={`/runs?flow=${flowId}`}
          className="inline-flex items-center gap-1 text-sm font-medium text-brand-ink hover:underline"
        >
          See all in Runs
          <ArrowRight className="h-3.5 w-3.5" aria-hidden />
        </Link>
        {/* D1: Prev/Next, never numbered pages — the source is keyset and has
            no honest total to page against. */}
        <Pager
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
