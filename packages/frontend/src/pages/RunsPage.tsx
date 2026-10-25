/**
 * /runs — the executions list (P2.7): every run in the workspace, newest
 * first, with status/steps/duration/cost per row; clicking a row opens the
 * step-by-step detail. Polls gently while any listed run is still moving.
 *
 * **Every filter is a URL search param** (OB-T7), so a filtered list is a
 * link a person can send to a colleague and the back button walks the
 * filters the way it walks pages. `?flow=<id>` is the same param the editor
 * has always linked here with.
 */

import { useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { AlertTriangle } from 'lucide-react';
import { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router';

import { RunFailureChip } from '../components/runs/RunFailureBanner';
import {
  RUN_STATUS_CHOICES,
  RUN_TRUST_CHOICES,
  RUN_WINDOWS,
} from '../components/runs/run-filters';
import { RunStatusBadge, startedByLabel } from '../components/runs/RunStatusBadge';
import { TrustStatusBadge } from '../trust/TrustStatusBadge';
import { AttentionQueue, Button, Checkbox, EmptyState, FilterButton, FilterChip, FilterRow, LIST_PAGE_FRAME, PageHeader, SortableTh, Table, TableFrame, TableSkeleton, Td, Th, Tr, type AttentionItem } from '../components/ui';
import { relativeTime } from '../editor/trigger-health';
import {
  listFlows,
  listRuns,
  listTriggerAttention,
  type StudioRun,
  type TriggerAttention,
} from '../lib/flows';
import {
  formatDuration,
  formatRunCost,
  formatRunVersion,
  formatTimestamp,
  formatUsd,
  runCostNote,
  runDurationMs,
  type RunCostBasis,
} from '../lib/format';
import { parseRunFailure } from '../lib/run-errors';
import { useSort } from '../lib/sort';

const MOVING = new Set(['queued', 'running']);

/* The choices themselves live beside the components that draw them: the
   editor's run drawer offers the same list against the same endpoint (D8),
   and two surfaces filtering one endpoint with two vocabularies is how a
   product ends up calling `awaiting_human` two different things. */
const WINDOWS = RUN_WINDOWS;
const STATUS_CHOICES = RUN_STATUS_CHOICES;
const TRUST_CHOICES = RUN_TRUST_CHOICES;

/** Nothing for a failure this build cannot classify — an unlabelled row beats
 *  a wrong label, and the run detail still explains it in full. */
function FailureChip({ run }: { run: StudioRun }) {
  const failure = parseRunFailure(run.error);
  return failure ? <RunFailureChip failure={failure} /> : null;
}

export function RunsPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const flowId = searchParams.get('flow') ?? undefined;
  const status = searchParams.get('status') ?? '';
  const sinceParam = searchParams.get('since');
  const since = sinceParam === null ? 30 : sinceParam === '' ? null : Number(sinceParam);
  const trustStatus = searchParams.get('trust') ?? '';
  const failuresOnly = searchParams.get('failures') === '1';
  // "Only failures" is a shortcut over the same status filter, so the two can
  // never disagree about what the server was asked for.
  const effectiveStatus = failuresOnly ? 'failed' : status;

  /** Rewrite one param, dropping it when empty so URLs stay legible. */
  const setParam = (key: string, value: string | null) => {
    const next = new URLSearchParams(searchParams);
    if (value === null || value === '') next.delete(key);
    else next.set(key, value);
    setSearchParams(next, { replace: false });
  };

  const [filtersOpen, setFiltersOpen] = useState(false);
  /** Only what the revealed row holds — "Only runs that failed" is on screen. */
  const activeFilters =
    (flowId ? 1 : 0) + (effectiveStatus ? 1 : 0) + (trustStatus ? 1 : 0) + (since !== 30 ? 1 : 0);

  const flows = useQuery({ queryKey: ['flows'], queryFn: () => listFlows() });

  const runs = useInfiniteQuery({
    queryKey: ['runs', flowId ?? null, effectiveStatus, trustStatus, since],
    queryFn: ({ pageParam }) =>
      listRuns({
        flowId,
        status: effectiveStatus || undefined,
        trustStatus: trustStatus || undefined,
        since: since ?? undefined,
        cursor: pageParam ?? undefined,
      }),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor,
    refetchInterval: (query) => {
      const items = query.state.data?.pages.flatMap((page) => page.items) ?? [];
      return items.some((run) => MOVING.has(run.status)) ? 2000 : false;
    },
  });
  const items: StudioRun[] = runs.data?.pages.flatMap((page) => page.items) ?? [];
  const filtered =
    Boolean(flowId) || Boolean(effectiveStatus) || Boolean(trustStatus) || since !== 30;

  // Client-side, over whatever's loaded so far (§7): the list is cursor-paginated
  // newest-first from the server, so a true full-dataset sort by cost/duration
  // would need a server-side order param and a per-column keyset cursor. This
  // covers the actual gap — "no sort control at all" — without that redesign;
  // "Older" keeps appending into whatever sort is active.
  const { sort, sorted, toggleSort } = useSort(items, {
    started: (run) => new Date(run.created_at).getTime(),
    steps: (run) => run.step_count,
    duration: (run) => runDurationMs(run) ?? -1,
    cost: (run) => run.total_cost_usd,
  });

  // A failing trigger creates no run, so it never shows in the list below — this
  // strip is how the owner learns a workflow stopped triggering. Narrowed to the
  // one flow when the list is (`?flow=`); a gentle poll matches the run poll.
  const attention = useQuery({
    queryKey: ['trigger-attention'],
    queryFn: listTriggerAttention,
    refetchInterval: 30000,
  });
  const alerts: TriggerAttention[] = (attention.data?.items ?? []).filter(
    (trigger) => !flowId || trigger.flow_id === flowId,
  );
  const attentionItems: AttentionItem[] = alerts.map((trigger) => ({
    id: trigger.trigger_id,
    tone: 'danger',
    icon: AlertTriangle,
    title: trigger.flow_name,
    meta: (
      <>
        {trigger.last_error ?? 'The last check failed.'}
        {trigger.last_fire_at && ` · last checked ${relativeTime(trigger.last_fire_at)}`}
      </>
    ),
    action: { label: 'Fix', to: `/flows/${trigger.flow_id}/edit` },
  }));

  return (
    <div className={LIST_PAGE_FRAME}>
      <PageHeader
        sticky
        title="Runs"
        lede="Every workflow run, step by step."
        docs="user-guide/runs/watching-runs"
        actions={
          filtered && (
            <Link to="/runs" className="text-sm font-medium text-brand-ink hover:underline">
              Clear filters
            </Link>
          )
        }
      />

      {/* The filters are `FilterChip`s over the **URL search params**, not local
          state — OB-T7: a filtered list is a link you can send someone, so
          `setParam` stays the store and the chips are only its face. That is
          also why `useListPipeline` is not here: the query is keyset-paginated
          server-side and there is no honest total to page against. */}
      <div className="mt-5 flex flex-wrap items-center gap-2" data-testid="run-filters">
        <FilterButton
          open={filtersOpen}
          onToggle={() => setFiltersOpen((open) => !open)}
          count={activeFilters}
          controls="run-filters-row"
        />
        <Checkbox
          label="Only runs that failed"
          checked={failuresOnly}
          onChange={(event) => setParam('failures', event.target.checked ? '1' : null)}
        />
      </div>

      <FilterRow
        id="run-filters-row"
        open={filtersOpen}
        onClear={activeFilters > 0 ? () => void navigate('/runs') : undefined}
      >
        <FilterChip
          label={
            flowId
              ? (flows.data?.items ?? []).find((flow) => flow.id === flowId)?.name ?? 'Workflow'
              : 'Workflow'
          }
          options={[
            { value: '', label: 'All workflows' },
            ...(flows.data?.items ?? []).map((flow) => ({ value: flow.id, label: flow.name })),
          ]}
          selected={flowId || undefined}
          defaultValue=""
          onSelect={(value) => setParam('flow', value || null)}
        />
        {/* Both the label and the selection read `effectiveStatus`, never the
            raw param: "only runs that failed" is a shortcut over this same
            filter, and a chip reading "Succeeded" while the server was asked
            for `failed` is the disagreement the old disabled-select prevented
            by other means. */}
        <FilterChip
          label={
            STATUS_CHOICES.find((choice) => choice.value === effectiveStatus)?.label ?? 'Status'
          }
          options={STATUS_CHOICES.map((choice) => ({ value: choice.value, label: choice.label }))}
          selected={effectiveStatus || undefined}
          defaultValue=""
          onSelect={(value) => setParam('status', value || null)}
        />
        <FilterChip
          label={TRUST_CHOICES.find((choice) => choice.value === trustStatus)?.label ?? 'Checks'}
          options={TRUST_CHOICES.map((choice) => ({ value: choice.value, label: choice.label }))}
          selected={trustStatus || undefined}
          defaultValue=""
          onSelect={(value) => setParam('trust', value || null)}
        />
        <FilterChip
          label={WINDOWS.find((entry) => entry.days === since)?.label ?? 'Time range'}
          options={WINDOWS.map((entry) => ({
            value: entry.days === null ? '' : String(entry.days),
            label: entry.label,
          }))}
          selected={since === null ? '' : String(since)}
          // 30 days is the resting window, so the chip only lights when you move it.
          defaultValue="30"
          onSelect={(value) => setParam('since', value === '' ? '' : value)}
        />
      </FilterRow>

      <AttentionQueue
        className="mt-6"
        title="Needs your attention"
        icon={AlertTriangle}
        items={attentionItems}
      />

      {runs.isLoading && <TableSkeleton className="mt-6" rows={5} columns={6} />}
      {runs.isError && (
        <p className="mt-6 text-sm text-danger-ink">
          Couldn’t load your runs — refresh to try again.
        </p>
      )}

      {runs.data &&
        items.length === 0 &&
        (filtered ? (
          /* "Nothing matched" is a different problem from "nothing exists", and
             sending someone to build a workflow would be wrong advice.
             `variant="results"` draws a solid border rather than the dashed one:
             the container is full, and the filters are what emptied it. */
          <EmptyState
            className="mt-6"
            variant="results"
            title="No runs match these filters."
            detail="Try a wider time range, or clear them."
            action={
              <Button className="mt-4" variant="secondary" onClick={() => void navigate('/runs')}>
                Clear filters
              </Button>
            }
          />
        ) : (
          <EmptyState
            className="mt-6"
            title="No runs yet."
            detail="Open a workflow and press Run — every execution lands here."
            action={
              <Button className="mt-4" variant="secondary" onClick={() => void navigate('/flows')}>
                Go to workflows
              </Button>
            }
          />
        ))}

      {items.length > 0 && (
        <TableFrame className="mt-6">
          <Table>
            <thead>
              <Tr>
                <Th>Workflow</Th>
                <Th>Version</Th>
                <Th>Status</Th>
                <Th>Checks</Th>
                <Th>Started by</Th>
                <SortableTh label="Started" sortKey="started" sort={sort} onSort={toggleSort} />
                <SortableTh label="Steps" sortKey="steps" sort={sort} onSort={toggleSort} numeric />
                <SortableTh label="Duration" sortKey="duration" sort={sort} onSort={toggleSort} numeric />
                <SortableTh label="Cost" sortKey="cost" sort={sort} onSort={toggleSort} numeric />
              </Tr>
            </thead>
            <tbody>
              {sorted.map((run) => (
                <Tr key={run.id} interactive 
                  onClick={() => void navigate(`/runs/${run.id}`)}
                >
                  <Td>
                    <span className="font-medium text-ink">{run.flow_name}</span>
                    <div className="font-mono text-sm text-ink-3">
                      run_{run.id.slice(0, 8)}
                    </div>
                  </Td>
                  {/* A3: which definition ran — a published version or the draft. */}
                  <Td className={run.flow_version > 0 ? 'text-ink-2' : 'text-ink-3'}>
                    {formatRunVersion(run.flow_version)}
                  </Td>
                  <Td>
                    <span className="flex flex-wrap items-center gap-1.5">
                      <RunStatusBadge status={run.status} />
                      {/* T3.2: beside "Failed", one word of blame. A page of
                          history separates "my config is broken" from "the
                          platform had a bad day" without opening a single run. */}
                      {run.status === 'failed' && <FailureChip run={run} />}
                    </span>
                  </Td>
                  <Td>
                    {/* Empty for a clean run: the column is here to make the
                        few runs the checks acted on findable, not to label
                        every row with the absence of an intervention. */}
                    <TrustStatusBadge status={run.trust_status} />
                  </Td>
                  <Td className="text-ink-2">{startedByLabel(run)}</Td>
                  <Td className="text-ink-3">{formatTimestamp(run.created_at)}</Td>
                  <Td className="text-right tabular-nums text-ink-2">
                    {run.step_count}
                  </Td>
                  <Td className="text-right tabular-nums text-ink-3">
                    {formatDuration(runDurationMs(run))}
                  </Td>
                  <Td
                    className="text-right tabular-nums text-ink-3"
                    title={
                      MOVING.has(run.status) ? undefined : runCostNote(runCostBasis(run) ?? NO_BASIS)
                    }
                  >
                    {/* The run row's own rollup, written when the run ended —
                        an unfinished run has not totalled anything yet. Worded
                        by `formatRunCost` so a pinned replay or a run that
                        metered nothing never reads `free`. */}
                    {MOVING.has(run.status) ? '—' : runCostLabel(run)}
                  </Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        </TableFrame>
      )}

      {runs.hasNextPage && (
        <div className="mt-4 flex justify-center">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => void runs.fetchNextPage()}
            disabled={runs.isFetchingNextPage}
          >
            {runs.isFetchingNextPage ? 'Loading…' : 'Older →'}
          </Button>
        </div>
      )}
    </div>
  );
}

const NO_BASIS: RunCostBasis = { meteredSteps: 1, pinnedSteps: 0, unpricedSteps: 0 };

/** The counts behind a run's total, or `null` from a server that predates them. */
function runCostBasis(run: StudioRun): RunCostBasis | null {
  if (run.metered_steps === undefined) return null;
  return {
    meteredSteps: run.metered_steps,
    pinnedSteps: run.pinned_steps ?? 0,
    unpricedSteps: run.unpriced_steps ?? 0,
  };
}

function runCostLabel(run: StudioRun): string {
  const basis = runCostBasis(run);
  return basis ? formatRunCost(run.total_cost_usd, basis) : formatUsd(run.total_cost_usd);
}
