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
import { Link, useNavigate, useSearchParams } from 'react-router';

import { RunFailureChip } from '../components/RunFailureBanner';
import { RunStatusBadge, startedByLabel } from '../components/RunStatusBadge';
import { TrustStatusBadge } from '../components/TrustStatusBadge';
import { AttentionQueue, type AttentionItem } from '../components/ui/attention-queue';
import { Button } from '../components/ui/button';
import { fieldClass } from '../components/ui/input';
import { SortableTh } from '../components/ui/sortable-th';
import { relativeTime } from '../editor/trigger-health';
import {
  listFlows,
  listRuns,
  listTriggerAttention,
  type StudioRun,
  type TriggerAttention,
} from '../lib/flows';
import { formatDuration, formatTimestamp, formatUsd, runDurationMs } from '../lib/format';
import { parseRunFailure } from '../lib/run-errors';
import { useSort } from '../lib/sort';

const MOVING = new Set(['queued', 'running']);

/** Presets in days; "any time" is the absence of the param, not a huge number. */
const WINDOWS: Array<{ label: string; days: number | null }> = [
  { label: 'Last 7 days', days: 7 },
  { label: 'Last 30 days', days: 30 },
  { label: 'Last 90 days', days: 90 },
  { label: 'Any time', days: null },
];

/** The statuses worth filtering to, in the order a person thinks of them. */
const STATUS_CHOICES: Array<{ label: string; value: string }> = [
  { label: 'Any status', value: '' },
  { label: 'Succeeded', value: 'succeeded' },
  { label: 'Failed', value: 'failed' },
  { label: 'Running', value: 'running,queued' },
  { label: 'Waiting for a person', value: 'awaiting_human' },
  { label: 'Cancelled', value: 'cancelled' },
];

/**
 * OB2-T8: what the guardrails did, which is a different question from how the
 * run ended — a blocked run can have succeeded. "Anything the checks did" is
 * the one most people want, so it leads and names the rungs it covers.
 */
const TRUST_CHOICES: Array<{ label: string; value: string }> = [
  { label: 'Any checks', value: '' },
  { label: 'Checks acted', value: 'flagged,redacted,regenerated,escalated,blocked' },
  { label: 'Blocked', value: 'blocked' },
  { label: 'Sent to a human', value: 'escalated' },
  { label: 'Flagged', value: 'flagged' },
];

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
    tone: 'critical',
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
    <div className="p-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-xl font-semibold text-ink">Runs</h1>
          <p className="mt-1 text-sm text-ink-3">
            Every time a workflow does its job, it shows up here — click any run to see what
            happened, step by step.
          </p>
        </div>
        {filtered && (
          <Link to="/runs" className="text-[13px] font-medium text-brand-ink hover:underline">
            Clear filters
          </Link>
        )}
      </div>

      <div className="mt-5 flex flex-wrap items-center gap-2" data-testid="run-filters">
        <select
          aria-label="Workflow"
          className={`${fieldClass} w-auto`}
          value={flowId ?? ''}
          onChange={(event) => setParam('flow', event.target.value || null)}
        >
          <option value="">All workflows</option>
          {(flows.data?.items ?? []).map((flow) => (
            <option key={flow.id} value={flow.id}>
              {flow.name}
            </option>
          ))}
        </select>
        <select
          aria-label="Status"
          className={`${fieldClass} w-auto`}
          value={status}
          disabled={failuresOnly}
          onChange={(event) => setParam('status', event.target.value || null)}
        >
          {STATUS_CHOICES.map((choice) => (
            <option key={choice.value} value={choice.value}>
              {choice.label}
            </option>
          ))}
        </select>
        <select
          aria-label="Checks"
          className={`${fieldClass} w-auto`}
          value={trustStatus}
          onChange={(event) => setParam('trust', event.target.value || null)}
        >
          {TRUST_CHOICES.map((choice) => (
            <option key={choice.value} value={choice.value}>
              {choice.label}
            </option>
          ))}
        </select>
        <select
          aria-label="Time range"
          className={`${fieldClass} w-auto`}
          value={since === null ? '' : String(since)}
          onChange={(event) => setParam('since', event.target.value === '' ? '' : event.target.value)}
        >
          {WINDOWS.map((window) => (
            <option key={window.label} value={window.days === null ? '' : String(window.days)}>
              {window.label}
            </option>
          ))}
        </select>
        <label className="flex items-center gap-1.5 text-[13px] text-ink-2">
          <input
            type="checkbox"
            checked={failuresOnly}
            onChange={(event) => setParam('failures', event.target.checked ? '1' : null)}
          />
          Only runs that failed
        </label>
      </div>

      <AttentionQueue
        className="mt-6"
        title="Needs your attention"
        icon={AlertTriangle}
        items={attentionItems}
      />

      {runs.isLoading && <p className="mt-6 text-sm text-ink-3">Loading…</p>}
      {runs.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn’t load your runs — refresh to try again.
        </p>
      )}

      {runs.data && items.length === 0 && (
        <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center">
          {filtered ? (
            // "Nothing matched" is a different problem from "nothing exists",
            // and sending someone to build a workflow would be wrong advice.
            <>
              <p className="text-sm text-ink-2">No runs match these filters.</p>
              <p className="mt-1 text-xs text-ink-3">Try a wider time range, or clear them.</p>
              <Button className="mt-4" variant="soft" onClick={() => void navigate('/runs')}>
                Clear filters
              </Button>
            </>
          ) : (
            <>
              <p className="text-sm text-ink-2">No runs yet.</p>
              <p className="mt-1 text-xs text-ink-3">
                Open a workflow and press Test run — every execution lands here.
              </p>
              <Button className="mt-4" variant="soft" onClick={() => void navigate('/flows')}>
                Go to workflows
              </Button>
            </>
          )}
        </div>
      )}

      {items.length > 0 && (
        <div className="mt-6 overflow-hidden rounded border border-hairline bg-surface shadow-card">
          <table className="w-full text-left text-[13.5px]">
            <thead>
              <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
                <th className="px-4.5 py-2.5 font-semibold">Workflow</th>
                <th className="px-4.5 py-2.5 font-semibold">Status</th>
                <th className="px-4.5 py-2.5 font-semibold">Checks</th>
                <th className="px-4.5 py-2.5 font-semibold">Started by</th>
                <SortableTh label="Started" sortKey="started" sort={sort} onSort={toggleSort} />
                <SortableTh
                  label="Steps"
                  sortKey="steps"
                  sort={sort}
                  onSort={toggleSort}
                  align="right"
                />
                <SortableTh
                  label="Duration"
                  sortKey="duration"
                  sort={sort}
                  onSort={toggleSort}
                  align="right"
                />
                <SortableTh label="Cost" sortKey="cost" sort={sort} onSort={toggleSort} align="right" />
              </tr>
            </thead>
            <tbody>
              {sorted.map((run) => (
                <tr
                  key={run.id}
                  className="cursor-pointer border-b border-hairline last:border-b-0 hover:bg-surface-2"
                  onClick={() => void navigate(`/runs/${run.id}`)}
                >
                  <td className="px-4.5 py-3">
                    <span className="font-medium text-ink">{run.flow_name}</span>
                    <div className="font-mono text-[12px] text-ink-3">
                      run_{run.id.slice(0, 8)}
                    </div>
                  </td>
                  <td className="px-4.5 py-3">
                    <span className="flex flex-wrap items-center gap-1.5">
                      <RunStatusBadge status={run.status} />
                      {/* T3.2: beside "Failed", one word of blame. A page of
                          history separates "my config is broken" from "the
                          platform had a bad day" without opening a single run. */}
                      {run.status === 'failed' && <FailureChip run={run} />}
                    </span>
                  </td>
                  <td className="px-4.5 py-3">
                    {/* Empty for a clean run: the column is here to make the
                        few runs the checks acted on findable, not to label
                        every row with the absence of an intervention. */}
                    <TrustStatusBadge status={run.trust_status} />
                  </td>
                  <td className="px-4.5 py-3 text-ink-2">{startedByLabel(run)}</td>
                  <td className="px-4.5 py-3 text-ink-3">{formatTimestamp(run.created_at)}</td>
                  <td className="px-4.5 py-3 text-right tabular-nums text-ink-2">
                    {run.step_count}
                  </td>
                  <td className="px-4.5 py-3 text-right tabular-nums text-ink-3">
                    {formatDuration(runDurationMs(run))}
                  </td>
                  <td className="px-4.5 py-3 text-right tabular-nums text-ink-3">
                    {/* The run row's own rollup, written when the run ended —
                        an unfinished run has not totalled anything yet. */}
                    {MOVING.has(run.status) ? '—' : formatUsd(run.total_cost_usd)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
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
