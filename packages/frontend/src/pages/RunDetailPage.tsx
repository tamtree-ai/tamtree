/**
 * /runs/:id — the run detail (P2.7): what happened, step by step, from
 * `run_steps` — per-node status, durations, and the persisted output items
 * for any selected step. Polls while the run is still moving; long-finished
 * runs read the same endpoints, so no event stream is needed (§6.10 row ⑥).
 */

import { useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router';

import { RunStatusBadge, startedByLabel } from '../components/RunStatusBadge';
import { KIND_TILE } from '../editor/tiles';
import type { NodeManifest } from '../editor/types';
import { api } from '../lib/api';
import { getNodeOutput, getRun, getRunSteps, type StepOut } from '../lib/flows';
import { formatDuration, formatTimestamp, runDurationMs } from '../lib/format';
import { cn } from '../lib/utils';

const TERMINAL_RUN = new Set(['succeeded', 'failed', 'cancelled']);
const POLL_MS = 1000;

/** The step worth opening first: the failure if there is one, else the last. */
export function autoPickStep(steps: StepOut[]): StepOut | null {
  if (steps.length === 0) return null;
  return steps.find((step) => step.status === 'failed') ?? steps[steps.length - 1];
}

function errorMessage(error: Record<string, unknown> | null): string {
  if (error && typeof error.message === 'string') return error.message;
  return error ? JSON.stringify(error) : 'This step failed.';
}

function Stat({ k, v, d }: { k: string; v: string; d: string }) {
  return (
    <div className="rounded border border-hairline bg-surface p-4 shadow-card">
      <div className="text-[12px] font-semibold uppercase tracking-wide text-ink-3">{k}</div>
      <div className="mt-1 text-lg font-semibold text-ink">{v}</div>
      <div className="mt-0.5 text-[12.5px] text-ink-3">{d}</div>
    </div>
  );
}

function StepInspector({
  runId,
  step,
  index,
  displayName,
}: {
  runId: string;
  step: StepOut;
  index: number;
  displayName: string;
}) {
  const finished = step.status === 'succeeded' || step.status === 'failed';
  const output = useQuery({
    queryKey: ['node-output', runId, step.node_id],
    queryFn: () => getNodeOutput(runId, step.node_id ?? ''),
    enabled: finished && step.node_id != null,
  });
  const ports = output.data ? Object.entries(output.data.ports) : [];

  return (
    <div className="rounded border border-hairline bg-surface shadow-card">
      <div className="flex items-center justify-between border-b border-hairline px-4.5 py-3">
        <h2 className="text-[14.5px] font-[650] text-ink">
          Step {index + 1} · {displayName}
        </h2>
        <RunStatusBadge status={step.status} />
      </div>
      <div className="p-4.5">
        {step.status === 'failed' && (
          <div className="mb-3 rounded bg-critical-soft px-3 py-2 text-[12.5px] text-critical-ink">
            {errorMessage(step.error)}
          </div>
        )}
        {!finished && (
          <p className="text-[12.5px] text-ink-3">Waiting for this step to finish…</p>
        )}
        {finished && (
          <>
            <p className="text-[12px] font-semibold uppercase tracking-wide text-ink-3">
              What came back
            </p>
            {output.isLoading && <p className="mt-2 text-[12.5px] text-ink-3">Loading output…</p>}
            {output.isError && (
              <p className="mt-2 text-[12.5px] text-critical-ink">
                Couldn’t load this step’s output.
              </p>
            )}
            {output.data && ports.length === 0 && (
              <p className="mt-2 text-[12.5px] text-ink-3">
                This step produced no output items.
              </p>
            )}
            {ports.map(([port, portItems]) => (
              <div key={port} className="mt-2">
                <p className="text-[12px] font-semibold text-ink-2">
                  {port} → {portItems.length} item{portItems.length === 1 ? '' : 's'}
                </p>
                <pre className="mt-1 overflow-x-auto rounded bg-surface-2 p-2 font-mono text-[11.5px] leading-relaxed text-ink">
                  {JSON.stringify(
                    portItems.map((item) => item.json),
                    null,
                    2,
                  )}
                </pre>
              </div>
            ))}
          </>
        )}
        <div className="mt-3 text-right text-[12px] text-ink-3">
          {formatDuration(step.duration_ms)}
        </div>
      </div>
    </div>
  );
}

export function RunDetailPage() {
  const { id = '' } = useParams();
  const [picked, setPicked] = useState<string | null>(null);

  const runQuery = useQuery({
    queryKey: ['run', id],
    queryFn: () => getRun(id),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status && TERMINAL_RUN.has(status) ? false : POLL_MS;
    },
  });
  const terminal = TERMINAL_RUN.has(runQuery.data?.status ?? '');

  const stepsQuery = useQuery({
    queryKey: ['run-steps', id],
    queryFn: () => getRunSteps(id),
    refetchInterval: terminal ? false : POLL_MS,
  });
  // The run can flip terminal between two step polls; fetch the final rows.
  const refetchSteps = stepsQuery.refetch;
  useEffect(() => {
    if (terminal) void refetchSteps();
  }, [terminal, refetchSteps]);

  const manifestsQuery = useQuery({
    queryKey: ['node-types'],
    queryFn: () => api<{ items: NodeManifest[] }>('/api/node-types'),
    staleTime: 5 * 60_000,
  });
  const manifests = new Map(
    (manifestsQuery.data?.items ?? []).map((manifest) => [manifest.name, manifest]),
  );

  if (runQuery.isLoading) {
    return <div className="p-8 text-sm text-ink-3">Loading…</div>;
  }
  if (runQuery.isError || !runQuery.data) {
    return (
      <div className="p-8 text-sm text-critical-ink">
        Couldn’t load this run — it may belong to another workspace.
      </div>
    );
  }

  const run = runQuery.data;
  const steps = stepsQuery.data?.items ?? [];
  const selected = (picked && steps.find((step) => step.node_id === picked)) || autoPickStep(steps);
  const failedIndex = steps.findIndex((step) => step.status === 'failed');
  const progressDetail =
    run.status === 'running' || run.status === 'queued'
      ? 'still working…'
      : failedIndex >= 0
        ? `stopped at step ${failedIndex + 1}`
        : 'all steps finished';

  return (
    <div className="p-8">
      <Link to="/runs" className="text-[13px] font-medium text-ink-3 hover:text-ink">
        ← Runs
      </Link>
      <div className="mt-2 flex items-start justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-xl font-semibold text-ink">{run.flow_name}</h1>
            <RunStatusBadge status={run.status} />
          </div>
          <p className="mt-1 text-sm text-ink-3">
            Started by {startedByLabel(run)} · {formatTimestamp(run.created_at)} ·{' '}
            <span className="font-mono text-[12.5px]">run_{run.id.slice(0, 8)}</span>
          </p>
        </div>
        <Link
          to={`/flows/${run.flow_id}/edit`}
          className="rounded border border-hairline bg-surface px-3 py-1.5 text-[13px] font-semibold text-ink-2 hover:bg-surface-2"
        >
          Open workflow
        </Link>
      </div>

      <div className="mt-6 grid gap-4 sm:grid-cols-3">
        <Stat k="Progress" v={`${steps.length} step${steps.length === 1 ? '' : 's'}`} d={progressDetail} />
        <Stat
          k="Duration"
          v={formatDuration(runDurationMs(run))}
          d={run.status === 'running' ? 'and counting' : 'from start to finish'}
        />
        <Stat k="Version" v={run.flow_version === 0 ? 'Draft' : `v${run.flow_version}`} d="what this run executed" />
      </div>

      <div className="mt-6 grid items-start gap-4 lg:grid-cols-[1.1fr_0.9fr]">
        <div className="rounded border border-hairline bg-surface shadow-card">
          <div className="flex items-center justify-between border-b border-hairline px-4.5 py-3">
            <h2 className="text-[14.5px] font-[650] text-ink">What happened, step by step</h2>
            <span className="text-[12px] text-ink-3">click a step for its output</span>
          </div>
          {steps.length === 0 && (
            <p className="px-4.5 py-6 text-[12.5px] text-ink-3">
              {terminal ? 'No steps were recorded for this run.' : 'Waiting for the first step…'}
            </p>
          )}
          <div>
            {steps.map((step, index) => {
              const manifest = manifests.get(step.node_type);
              const tile = KIND_TILE[manifest?.kind ?? 'action'];
              const isSelected = selected?.node_id === step.node_id && step.node_id != null;
              return (
                <button
                  key={`${step.step_index}-${step.node_id ?? index}`}
                  type="button"
                  onClick={() => step.node_id && setPicked(step.node_id)}
                  className={cn(
                    'flex w-full items-center gap-3 border-b border-hairline px-4.5 py-3 text-left last:border-b-0 hover:bg-surface-2',
                    isSelected && 'bg-surface-2',
                  )}
                >
                  <span
                    className={cn(
                      'flex size-7 shrink-0 items-center justify-center rounded text-[13px]',
                      tile.className,
                    )}
                  >
                    {tile.glyph}
                  </span>
                  <span className="min-w-0 grow">
                    <span className="block text-[13.5px] font-medium text-ink">
                      {index + 1} · {manifest?.display_name ?? step.node_type}
                    </span>
                    <span className="block truncate font-mono text-[12px] text-ink-3">
                      {step.node_id ?? '—'}
                    </span>
                  </span>
                  <span className="flex shrink-0 items-center gap-2.5">
                    <span className="tabular-nums text-[12px] text-ink-3">
                      {formatDuration(step.duration_ms)}
                    </span>
                    <RunStatusBadge status={step.status} />
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        {selected ? (
          <StepInspector
            runId={run.id}
            step={selected}
            index={steps.indexOf(selected)}
            displayName={manifests.get(selected.node_type)?.display_name ?? selected.node_type}
          />
        ) : (
          <div className="rounded border border-dashed border-hairline-2 bg-surface p-6 text-center text-[12.5px] text-ink-3">
            Select a step to see its output.
          </div>
        )}
      </div>
    </div>
  );
}
