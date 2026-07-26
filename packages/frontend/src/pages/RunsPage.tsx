/**
 * /runs — the executions list (P2.7): every run in the workspace, newest
 * first, with status/steps/duration per row; clicking a row opens the
 * step-by-step detail. Polls gently while any listed run is still moving.
 * `?flow=<id>` narrows the list to one workflow (the editor links here).
 */

import { useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { Link, useNavigate, useSearchParams } from 'react-router';

import { RunStatusBadge, startedByLabel } from '../components/RunStatusBadge';
import { Button } from '../components/ui/button';
import { relativeTime } from '../editor/trigger-health';
import {
  listRuns,
  listTriggerAttention,
  type StudioRun,
  type TriggerAttention,
} from '../lib/flows';
import { formatDuration, formatTimestamp, runDurationMs } from '../lib/format';

const MOVING = new Set(['queued', 'running']);

export function RunsPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const flowId = searchParams.get('flow') ?? undefined;

  const runs = useInfiniteQuery({
    queryKey: ['runs', flowId ?? null],
    queryFn: ({ pageParam }) => listRuns({ flowId, cursor: pageParam ?? undefined }),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor,
    refetchInterval: (query) => {
      const items = query.state.data?.pages.flatMap((page) => page.items) ?? [];
      return items.some((run) => MOVING.has(run.status)) ? 2000 : false;
    },
  });
  const items: StudioRun[] = runs.data?.pages.flatMap((page) => page.items) ?? [];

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
        {flowId && (
          <Link to="/runs" className="text-[13px] font-medium text-brand-ink hover:underline">
            Showing one workflow — see all runs
          </Link>
        )}
      </div>

      {alerts.length > 0 && (
        <div className="mt-6 overflow-hidden rounded border border-critical-soft bg-critical-soft/40">
          <div className="flex items-center gap-2 px-4 py-2.5">
            <span className="h-2 w-2 shrink-0 rounded-full bg-critical" aria-hidden />
            <h2 className="text-[13.5px] font-semibold text-critical-ink">
              {alerts.length === 1
                ? '1 workflow isn’t triggering'
                : `${alerts.length} workflows aren’t triggering`}
            </h2>
          </div>
          <ul className="border-t border-critical-soft">
            {alerts.map((trigger) => (
              <li
                key={trigger.trigger_id}
                className="border-b border-critical-soft/60 last:border-b-0"
              >
                <Link
                  to={`/flows/${trigger.flow_id}/edit`}
                  className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5 px-4 py-2.5 hover:bg-critical-soft/60"
                >
                  <span className="font-medium text-ink">{trigger.flow_name}</span>
                  <span className="text-[13px] text-ink-2">
                    {trigger.last_error ?? 'The last check failed.'}
                  </span>
                  {trigger.last_fire_at && (
                    <span className="text-[12px] text-ink-3">
                      · last checked {relativeTime(trigger.last_fire_at)}
                    </span>
                  )}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}

      {runs.isLoading && <p className="mt-6 text-sm text-ink-3">Loading…</p>}
      {runs.isError && (
        <p className="mt-6 text-sm text-critical-ink">
          Couldn’t load your runs — refresh to try again.
        </p>
      )}

      {runs.data && items.length === 0 && (
        <div className="mt-6 flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-16 text-center">
          <p className="text-sm text-ink-2">No runs yet.</p>
          <p className="mt-1 text-xs text-ink-3">
            Open a workflow and press Test run — every execution lands here.
          </p>
          <Button className="mt-4" variant="soft" onClick={() => void navigate('/flows')}>
            Go to workflows
          </Button>
        </div>
      )}

      {items.length > 0 && (
        <div className="mt-6 overflow-hidden rounded border border-hairline bg-surface shadow-card">
          <table className="w-full text-left text-[13.5px]">
            <thead>
              <tr className="border-b border-hairline text-[12px] uppercase tracking-wide text-ink-3">
                <th className="px-4.5 py-2.5 font-semibold">Workflow</th>
                <th className="px-4.5 py-2.5 font-semibold">Status</th>
                <th className="px-4.5 py-2.5 font-semibold">Started by</th>
                <th className="px-4.5 py-2.5 font-semibold">Started</th>
                <th className="px-4.5 py-2.5 text-right font-semibold">Steps</th>
                <th className="px-4.5 py-2.5 text-right font-semibold">Duration</th>
              </tr>
            </thead>
            <tbody>
              {items.map((run) => (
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
                    <RunStatusBadge status={run.status} />
                  </td>
                  <td className="px-4.5 py-3 text-ink-2">{startedByLabel(run)}</td>
                  <td className="px-4.5 py-3 text-ink-3">{formatTimestamp(run.created_at)}</td>
                  <td className="px-4.5 py-3 text-right tabular-nums text-ink-2">
                    {run.step_count}
                  </td>
                  <td className="px-4.5 py-3 text-right tabular-nums text-ink-3">
                    {formatDuration(runDurationMs(run))}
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
