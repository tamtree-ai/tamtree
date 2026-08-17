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

import { ArrowRight } from 'lucide-react';
import { Link } from 'react-router';

import { Button, EmptyState, Pager, Table, TableSkeleton, Th, Tr } from '../../components/ui';
import type { StudioRun } from '../../lib/flows';
import { RunRow } from './RunRow';
import type { RunListController } from './useRunList';

export interface RunListViewProps {
  flowId: string;
  list: RunListController;
  /** The run the editor is showing, so its row can say so. */
  pinnedRunId: string | null;
  onSelect: (runId: string) => void;
  /** B3: whether a filter is narrowing the list — decides which of the two
   *  empty states is the truthful one. */
  filtered?: boolean;
  onClearFilters?: () => void;
}

const COLUMNS = 8;

export function RunListView({
  flowId,
  list,
  pinnedRunId,
  onSelect,
  filtered = false,
  onClearFilters,
}: RunListViewProps) {
  return (
    <div className="flex h-full min-h-0 flex-col">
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
          (filtered ? (
            /* "Nothing matched" is a different problem from "nothing exists",
               and telling someone to press Run would be wrong advice. */
            <EmptyState
              className="m-3"
              variant="results"
              title="No runs match these filters."
              detail="Try a wider time range, or clear them."
              action={
                onClearFilters && (
                  <Button className="mt-4" variant="secondary" onClick={onClearFilters}>
                    Clear filters
                  </Button>
                )
              }
            />
          ) : (
            <EmptyState
              className="m-3"
              title="No runs yet."
              detail="Press Run — every execution of this workflow lands here."
            />
          ))}

        {list.items.length > 0 && (
          <Table>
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
