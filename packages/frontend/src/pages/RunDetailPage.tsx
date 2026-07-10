/**
 * /runs/:id — the run detail (P2.7): what happened, step by step, from
 * `run_steps` — per-node status, durations, and the persisted output items
 * for any selected step. Polls while the run is still moving; long-finished
 * runs read the same endpoints, so no event stream is needed (§6.10 row ⑥).
 */

import { useMutation, useQuery } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router';

import { RunStatusBadge, startedByLabel } from '../components/RunStatusBadge';
import { Button } from '../components/ui/button';
import { KIND_TILE } from '../editor/tiles';
import type { NodeManifest } from '../editor/types';
import { api } from '../lib/api';
import { listEvalSuites, seedCaseFromRun } from '../lib/evals';
import { getNodeOutput, getRun, getRunSteps, type StepOut } from '../lib/flows';
import { formatDuration, formatTimestamp, runDurationMs } from '../lib/format';
import { createProposal, type CreateProposalBody } from '../lib/proposals';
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

/** Where a "suggest a fix" on this step should land (P7.7 trace-to-fix):
 *  a crew delegation step targets that member's instructions, any other crew
 *  step targets the lead, and an LLM Chat step targets its system prompt.
 *  Steps with no instruction surface (triggers, data nodes) return null. */
export function proposalTarget(
  step: StepOut,
): { body: Omit<CreateProposalBody, 'run_id' | 'proposed_value' | 'rationale'>; label: string } | null {
  if (step.node_type === 'crew.delegate') {
    const member = step.node_id?.split(':').slice(2).join(':');
    if (member) return { body: { member_name: member }, label: `${member}’s instructions` };
    return { body: {}, label: 'the crew’s instructions' };
  }
  if (step.node_type.startsWith('crew.')) {
    return { body: {}, label: 'the crew’s instructions' };
  }
  if (step.node_type === 'tamtree.llm_chat' && step.node_id) {
    return {
      body: { node_id: step.node_id, param: 'system_prompt' },
      label: 'this step’s system prompt',
    };
  }
  return null;
}

function DialogShell({
  title,
  subtitle,
  onClose,
  children,
}: {
  title: string;
  subtitle: string;
  onClose: () => void;
  children: React.ReactNode;
}) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4"
      role="presentation"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-label={title}
        className="w-full max-w-lg rounded border border-hairline bg-surface shadow-card"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-start justify-between border-b border-hairline px-5 py-4">
          <div>
            <h2 className="text-[15px] font-semibold text-ink">{title}</h2>
            <p className="mt-0.5 text-[13px] text-ink-3">{subtitle}</p>
          </div>
          <button type="button" className="text-ink-3 hover:text-ink" aria-label="Close" onClick={onClose}>
            ✕
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

const FIELD_CLASS =
  'w-full rounded-[8px] border border-hairline-2 bg-surface px-[11px] py-[7px] text-[13px] text-ink placeholder:text-ink-3 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-brand';

function AddToSuiteDialog({
  runId,
  step,
  onClose,
}: {
  runId: string;
  step: StepOut;
  onClose: () => void;
}) {
  const suites = useQuery({ queryKey: ['eval-suites'], queryFn: listEvalSuites });
  const [suiteId, setSuiteId] = useState('');
  const add = useMutation({
    mutationFn: () => seedCaseFromRun(suiteId, runId, { nodeId: step.node_id ?? undefined }),
  });
  const items = suites.data?.items ?? [];
  const savedTo = items.find((suite) => suite.id === suiteId)?.name ?? 'the suite';

  return (
    <DialogShell
      title="Add to eval suite"
      subtitle="Turns what this step saw into a repeatable test case."
      onClose={onClose}
    >
      <div className="space-y-3 px-5 py-4">
        {add.isSuccess ? (
          <p className="text-[13px] text-ink-2">
            Saved — this run is now a test case in <span className="font-semibold">{savedTo}</span>
            . Attach the suite as a publish gate to guard against regressions.
          </p>
        ) : (
          <>
            <label className="block text-[12.5px] font-semibold text-ink-2" htmlFor="case-suite">
              Which suite should test it?
            </label>
            <select
              id="case-suite"
              className={FIELD_CLASS}
              value={suiteId}
              onChange={(event) => setSuiteId(event.target.value)}
            >
              <option value="">Choose a suite…</option>
              {items.map((suite) => (
                <option key={suite.id} value={suite.id}>
                  {suite.name}
                </option>
              ))}
            </select>
            {items.length === 0 && !suites.isLoading && (
              <p className="text-[12.5px] text-ink-3">
                No eval suites yet — create one on the Evaluations page first.
              </p>
            )}
            {add.isError && (
              <p className="text-[12.5px] text-critical-ink">
                {add.error instanceof Error ? add.error.message : 'Couldn’t save the case.'}
              </p>
            )}
          </>
        )}
      </div>
      <div className="flex items-center justify-end gap-2 border-t border-hairline px-5 py-3.5">
        <Button variant="ghost" size="sm" onClick={onClose}>
          {add.isSuccess ? 'Done' : 'Cancel'}
        </Button>
        {!add.isSuccess && (
          <Button size="sm" disabled={!suiteId || add.isPending} onClick={() => add.mutate()}>
            {add.isPending ? 'Saving…' : 'Save as test case'}
          </Button>
        )}
      </div>
    </DialogShell>
  );
}

function SuggestFixDialog({
  runId,
  target,
  onClose,
}: {
  runId: string;
  target: NonNullable<ReturnType<typeof proposalTarget>>;
  onClose: () => void;
}) {
  const [proposed, setProposed] = useState('');
  const [why, setWhy] = useState('');
  const suggest = useMutation({
    mutationFn: () =>
      createProposal({ run_id: runId, proposed_value: proposed, rationale: why, ...target.body }),
  });

  return (
    <DialogShell
      title="Suggest a fix"
      subtitle={`Propose new wording for ${target.label}.`}
      onClose={onClose}
    >
      <div className="space-y-3 px-5 py-4">
        {suggest.isSuccess ? (
          <p className="text-[13px] text-ink-2">
            Suggestion saved. Review and apply it under{' '}
            <Link to="/proposals" className="font-semibold text-brand-ink hover:underline">
              Suggested fixes
            </Link>
            &nbsp;— it only goes live when the workflow is published (which runs its eval gate).
          </p>
        ) : (
          <>
            <div>
              <label
                className="mb-1.5 block text-[12.5px] font-semibold text-ink-2"
                htmlFor="fix-proposed"
              >
                What should {target.label} say instead?
              </label>
              <textarea
                id="fix-proposed"
                rows={6}
                className={FIELD_CLASS}
                value={proposed}
                onChange={(event) => setProposed(event.target.value)}
              />
            </div>
            <div>
              <label
                className="mb-1.5 block text-[12.5px] font-semibold text-ink-2"
                htmlFor="fix-why"
              >
                Why? <span className="font-normal text-ink-3">(optional)</span>
              </label>
              <textarea
                id="fix-why"
                rows={2}
                className={FIELD_CLASS}
                placeholder="What went wrong in this run?"
                value={why}
                onChange={(event) => setWhy(event.target.value)}
              />
            </div>
            {suggest.isError && (
              <p className="text-[12.5px] text-critical-ink">
                {suggest.error instanceof Error
                  ? suggest.error.message
                  : 'Couldn’t save the suggestion.'}
              </p>
            )}
          </>
        )}
      </div>
      <div className="flex items-center justify-end gap-2 border-t border-hairline px-5 py-3.5">
        <Button variant="ghost" size="sm" onClick={onClose}>
          {suggest.isSuccess ? 'Done' : 'Cancel'}
        </Button>
        {!suggest.isSuccess && (
          <Button
            size="sm"
            disabled={!proposed.trim() || suggest.isPending}
            onClick={() => suggest.mutate()}
          >
            {suggest.isPending ? 'Saving…' : 'Save suggestion'}
          </Button>
        )}
      </div>
    </DialogShell>
  );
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
  // P7.7 trace-to-fix: turn this step into an eval case / an instruction fix.
  const [action, setAction] = useState<'case' | 'fix' | null>(null);
  const fixTarget = proposalTarget(step);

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
        {finished && (
          <div className="mt-3 flex items-center gap-2 border-t border-hairline pt-3">
            <Button variant="ghost" size="sm" onClick={() => setAction('case')}>
              Add to eval suite
            </Button>
            {fixTarget && (
              <Button variant="ghost" size="sm" onClick={() => setAction('fix')}>
                Suggest a fix
              </Button>
            )}
            <span className="ml-auto text-[12px] text-ink-3">
              {formatDuration(step.duration_ms)}
            </span>
          </div>
        )}
        {!finished && (
          <div className="mt-3 text-right text-[12px] text-ink-3">
            {formatDuration(step.duration_ms)}
          </div>
        )}
      </div>
      {action === 'case' && (
        <AddToSuiteDialog runId={runId} step={step} onClose={() => setAction(null)} />
      )}
      {action === 'fix' && fixTarget && (
        <SuggestFixDialog runId={runId} target={fixTarget} onClose={() => setAction(null)} />
      )}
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
