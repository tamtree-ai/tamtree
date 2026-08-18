/**
 * /runs/:id — the run detail (P2.7): what happened, step by step, from
 * `run_steps` — per-node status, durations, token/cost usage, and the
 * persisted output items for any selected step, over a timeline showing where
 * the run's wall-clock actually went (OB-T5).
 *
 * **Live runs follow the §17.4 stream** rather than polling every second: a
 * `step_start`/`step_complete` refetches the step rows, so the page reacts to
 * the run instead of asking after it. Polling stays as the fallback — if the
 * stream errors, or the browser never opened one, the original 1 s cadence
 * takes over — and a finished run reads the same endpoints with neither
 * (§6.10 row ⑥).
 */

import { useMutation, useQuery } from '@tanstack/react-query';
import { useCallback, useEffect, useState } from 'react';
import { CircleStop, ExternalLink, Gauge, GitBranch } from 'lucide-react';
import { Link, useParams } from 'react-router';

import { AgentTracePanel, hasAgentTrace } from '../components/runs/AgentTracePanel';
import { RunFailureBanner } from '../components/runs/RunFailureBanner';
import { RunStatusBadge, startedByLabel } from '../components/runs/RunStatusBadge';
import { TrustStatusBadge } from '../trust/TrustStatusBadge';
import { RunTimeline } from '../components/runs/RunTimeline';
import {
  Button,
  ConfirmDialog,
  DETAIL_PAGE_FRAME,
  DETAIL_PAGE_WRAPPER,
  Field,
  Input,
  Label,
  LogBlock,
  MetaBar,
  Modal,
  Skeleton,
  PageHeader,
  Section,
  StatStrip,
  Textarea,
  buttonClass,
  fieldClass,
} from '../components/ui';
import { usePageHeader } from '../layouts/AppShell';
import { KIND_TILE, tileFor, tileStyle } from '../editor/tiles';
import type { NodeManifest } from '../editor/types';
import { useRunStream } from '../hooks/useRunStream';
import { ApiError, api } from '../lib/api';
import { listEvalSuites, seedCaseFromRun } from '../lib/evals';
import { listRunTraceLinks } from '../lib/observability';
import {
  cancelRun,
  getNodeOutput,
  getRun,
  getRunEvents,
  getRunOutput,
  getRunSteps,
  postRunDecision,
  type RunEventOut,
  type StepOut,
  type StudioRun,
} from '../lib/flows';
import {
  formatDuration,
  formatTimestamp,
  formatTokens,
  formatUsd,
  runDurationMs,
} from '../lib/format';
import { createProposal, type CreateProposalBody } from '../lib/proposals';
import { parseRunFailure, parseStepFailure } from '../lib/run-errors';
import { cn } from '../lib/utils';

const TERMINAL_RUN = new Set(['succeeded', 'failed', 'cancelled']);
const POLL_MS = 1000;

/** Stream frames that mean the step rows have changed underneath us. */
const STEP_EVENTS = new Set(['step_start', 'step_complete', 'run_complete', 'run_failed']);

/**
 * The run's usage. The run row's rollup is server truth, but it is only
 * written in the terminal transition — so while a run is still going we sum
 * the steps we have, and switch to the authoritative total once it lands.
 */
export function runUsage(
  run: Pick<StudioRun, 'tokens_in' | 'tokens_out' | 'total_cost_usd' | 'status'>,
  steps: StepOut[],
): { tokens: number; cost: number } {
  if (TERMINAL_RUN.has(run.status) && (run.tokens_in || run.tokens_out || run.total_cost_usd)) {
    return { tokens: run.tokens_in + run.tokens_out, cost: run.total_cost_usd };
  }
  return {
    tokens: steps.reduce((sum, step) => sum + step.tokens_in + step.tokens_out, 0),
    cost: steps.reduce((sum, step) => sum + step.cost_usd, 0),
  };
}

/** The step worth opening first: the failure if there is one, else the last. */
export function autoPickStep(steps: StepOut[]): StepOut | null {
  if (steps.length === 0) return null;
  return steps.find((step) => step.status === 'failed') ?? steps[steps.length - 1];
}

/**
 * Why a step failed, laid out so the author can act without opening a log.
 *
 * The three optional pieces each answer a different question and so each get
 * their own line: `field` says which parameter to open, `expression` shows the
 * text to edit (verbatim, in the `{{ }}` the author typed), and `hint` says
 * what to do about it. A failure with none of them — a node that raised a
 * plain error — degrades to just the sentence, which is what this box has
 * always shown.
 */
function StepFailureNotice({ error }: { error: Record<string, unknown> | null }) {
  const failure = parseStepFailure(error);
  return (
    <div className="mb-3 rounded bg-danger-soft px-3 py-2 text-sm text-danger-ink">
      {failure.field && (
        <p className="mb-0.5 font-semibold">
          Problem with the “{failure.field}” setting on this step
        </p>
      )}
      <p>{failure.message}</p>
      {failure.expression && (
        <LogBlock wrap className="mt-1.5">
          {`{{ ${failure.expression.trim()} }}`}
        </LogBlock>
      )}
      {failure.hint && <p className="mt-1.5 text-ink-2">{failure.hint}</p>}
    </div>
  );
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
    <Modal
      isOpen
      onClose={onClose}
      title="Add to eval suite"
      description="Turns what this step saw into a repeatable test case."
      maxWidth={480}
      footer={
        <>
          <Button variant="ghost" size="sm" onClick={onClose}>
            {add.isSuccess ? 'Done' : 'Cancel'}
          </Button>
          {!add.isSuccess && (
            <Button size="sm" disabled={!suiteId || add.isPending} onClick={() => add.mutate()}>
              {add.isPending ? 'Saving…' : 'Save as test case'}
            </Button>
          )}
        </>
      }
    >
      <div className="space-y-3">
        {add.isSuccess ? (
          <p className="text-sm text-ink-2">
            Saved — this run is now a test case in <span className="font-semibold">{savedTo}</span>
            . Attach the suite as a publish gate to guard against regressions.
          </p>
        ) : (
          <>
            <Label htmlFor="case-suite">Which suite should test it?</Label>
            <select
              id="case-suite"
              className={fieldClass}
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
              <p className="text-sm text-ink-3">
                No eval suites yet — create one on the Evaluations page first.
              </p>
            )}
            {add.isError && (
              <p className="text-sm text-danger-ink">
                {add.error instanceof Error ? add.error.message : 'Couldn’t save the case.'}
              </p>
            )}
          </>
        )}
      </div>
    </Modal>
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
    <Modal
      isOpen
      onClose={onClose}
      title="Suggest a fix"
      description={`Propose new wording for ${target.label}.`}
      footer={
        <>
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
        </>
      }
    >
      <div className="space-y-3">
        {suggest.isSuccess ? (
          <p className="text-sm text-ink-2">
            Suggestion saved. Review and apply it under{' '}
            <Link to="/proposals" className="font-semibold text-brand-ink hover:underline">
              Suggested fixes
            </Link>
            &nbsp;— it only goes live when the workflow is published (which runs its eval gate).
          </p>
        ) : (
          <>
            <Field htmlFor="fix-proposed" label={`What should ${target.label} say instead?`}>
              {(field) => (
                <Textarea
                  {...field}
                  rows={6}
                  value={proposed}
                  onChange={(event) => setProposed(event.target.value)}
                />
              )}
            </Field>
            <Field
              htmlFor="fix-why"
              label={
                <>
                  Why? <span className="font-normal normal-case">(optional)</span>
                </>
              }
            >
              {(field) => (
                <Textarea
                  {...field}
                  rows={2}
                  placeholder="What went wrong in this run?"
                  value={why}
                  onChange={(event) => setWhy(event.target.value)}
                />
              )}
            </Field>
            {suggest.isError && (
              <p className="text-sm text-danger-ink">
                {suggest.error instanceof Error
                  ? suggest.error.message
                  : 'Couldn’t save the suggestion.'}
              </p>
            )}
          </>
        )}
      </div>
    </Modal>
  );
}

/** What a parked run is asking, read off the §17.4 `awaiting_human` frame. */
export interface PendingApproval {
  nodeId: string;
  title: string;
  message: string;
}

/**
 * The gate a run is currently parked on, or null.
 *
 * Read from the persisted trace rather than held in component state, so the
 * banner survives a reload — a run can sit here for a day, and whoever
 * eventually opens the page was almost certainly not watching the stream when
 * it parked. The last frame wins: a flow with two gates parks on each in turn.
 */
export function pendingApproval(
  run: Pick<StudioRun, 'status'>,
  events: RunEventOut[],
): PendingApproval | null {
  if (run.status !== 'awaiting_human') return null;
  for (let i = events.length - 1; i >= 0; i -= 1) {
    const { event, payload } = events[i];
    if (event !== 'awaiting_human' || payload.kind !== 'approval') continue;
    const detail = (payload.payload ?? {}) as Record<string, unknown>;
    const nodeId = typeof detail.node_id === 'string' ? detail.node_id : '';
    if (!nodeId) continue; // a crew's gate — answered through its conversation
    return {
      nodeId,
      title: typeof payload.prompt === 'string' ? payload.prompt : 'Approval needed',
      message: typeof detail.message === 'string' ? detail.message : '',
    };
  }
  return null;
}

/**
 * The parked-run banner: what is being asked, and the two buttons that answer
 * it. A 409 is the expected case, not an edge case — two reviewers open the
 * same run — so it reads as "someone already answered" and refetches rather
 * than offering a retry of a decision that no longer applies.
 */
function ApprovalBanner({
  runId,
  pending,
  onAnswered,
}: {
  runId: string;
  pending: PendingApproval;
  onAnswered: () => void;
}) {
  const [note, setNote] = useState('');
  const decide = useMutation({
    mutationFn: (decision: 'approve' | 'reject') =>
      postRunDecision(runId, { node_id: pending.nodeId, decision, message: note }),
    onSettled: onAnswered,
  });
  const raced = decide.error instanceof ApiError && decide.error.status === 409;

  return (
    <div className="mt-6 rounded border border-warn-ink/25 bg-warn-soft p-4.5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-base font-[650] text-warn-ink">{pending.title}</h2>
          <p className="mt-1 text-sm text-ink-2">
            {pending.message || 'This run is waiting for you before it goes any further.'}
          </p>
          <p className="mt-1 font-mono text-xs text-ink-3">{pending.nodeId}</p>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <Button
            variant="ghost"
            size="sm"
            disabled={decide.isPending}
            onClick={() => decide.mutate('reject')}
          >
            Reject
          </Button>
          <Button size="sm" disabled={decide.isPending} onClick={() => decide.mutate('approve')}>
            {decide.isPending ? 'Sending…' : 'Approve'}
          </Button>
        </div>
      </div>
      <Input
        className="mt-3"
        aria-label="Note on this decision"
        placeholder="Add a note (optional) — it travels with the decision"
        value={note}
        disabled={decide.isPending}
        onChange={(event) => setNote(event.target.value)}
      />
      {decide.isError && (
        <p className="mt-2 text-sm text-danger-ink">
          {raced
            ? 'Someone already answered this — refreshing.'
            : decide.error instanceof Error
              ? decide.error.message
              : 'Couldn’t send that decision.'}
        </p>
      )}
    </div>
  );
}

function Stat({ k, v, d }: { k: string; v: string; d: string }) {
  return (
    <div className="rounded border border-line bg-surface p-4">
      <div className="text-xs font-semibold uppercase tracking-wide text-ink-3">{k}</div>
      <div className="mt-1 text-lg font-semibold text-ink">{v}</div>
      <div className="mt-0.5 text-sm text-ink-3">{d}</div>
    </div>
  );
}

/**
 * What a step spent (OB-T5). Silent for steps that never called a model —
 * a data node showing "0 tokens · free" is noise, not information.
 */
function StepUsage({ step }: { step: StepOut }) {
  const tokens = step.tokens_in + step.tokens_out;
  if (tokens === 0 && step.cost_usd === 0 && !step.model) return null;
  return (
    <span className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-ink-3">
      {step.model && (
        <span className="rounded bg-surface-2 px-1.5 py-0.5 font-mono">{step.model}</span>
      )}
      {tokens > 0 && <span className="tabular-nums">{formatTokens(tokens)} tokens</span>}
      {step.cost_usd > 0 && <span className="tabular-nums">{formatUsd(step.cost_usd)}</span>}
    </span>
  );
}

function StepInspector({
  runId,
  step,
  index,
  displayName,
  traceEvents,
  traceLoading,
}: {
  runId: string;
  step: StepOut;
  index: number;
  displayName: string;
  traceEvents: RunEventOut[];
  traceLoading: boolean;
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
    <div className="rounded border border-line bg-surface">
      <div className="flex items-center justify-between border-b border-line px-6 py-3">
        <h2 className="text-base font-[650] text-ink">
          Step {index + 1} · {displayName}
        </h2>
        <RunStatusBadge status={step.status} />
      </div>
      <div className="p-4.5">
        {step.status === 'failed' && <StepFailureNotice error={step.error} />}
        {!finished && (
          <p className="text-sm text-ink-3">Waiting for this step to finish…</p>
        )}
        {finished && (
          <>
            <p className="text-xs font-semibold uppercase tracking-wide text-ink-3">
              What came back
            </p>
            {output.isLoading && <p className="mt-2 text-sm text-ink-3">Loading output…</p>}
            {output.isError && (
              <p className="mt-2 text-sm text-danger-ink">
                Couldn’t load this step’s output.
              </p>
            )}
            {output.data && ports.length === 0 && (
              <p className="mt-2 text-sm text-ink-3">
                This step produced no output items.
              </p>
            )}
            {ports.map(([port, portItems]) => (
              <div key={port} className="mt-2">
                <p className="text-sm font-semibold text-ink-2">
                  {port} → {portItems.length} item{portItems.length === 1 ? '' : 's'}
                </p>
                <LogBlock className="mt-1">
                  {JSON.stringify(
                    portItems.map((item) => item.json),
                    null,
                    2,
                  )}
                </LogBlock>
              </div>
            ))}
          </>
        )}
        {hasAgentTrace(step) && (
          <AgentTracePanel
            runId={runId}
            step={step}
            events={traceEvents}
            loading={traceLoading}
          />
        )}
        {finished && (
          <div className="mt-3 flex items-center gap-2 border-t border-line pt-3">
            <Button variant="ghost" size="sm" onClick={() => setAction('case')}>
              Add to eval suite
            </Button>
            {fixTarget && (
              <Button variant="ghost" size="sm" onClick={() => setAction('fix')}>
                Suggest a fix
              </Button>
            )}
            <span className="ml-auto text-sm text-ink-3">
              {formatDuration(step.duration_ms)}
            </span>
          </div>
        )}
        {!finished && (
          <div className="mt-3 text-right text-sm text-ink-3">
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

/**
 * The run's own output — what "Finished, no output" used to mean before
 * `runs.output_ref` was assembled: a succeeded run whose result is not
 * obvious from the step list (the last step's output, or an explicit
 * respond-to-webhook step) now has a place to show it, once instead of
 * per-step. Silent for a run with nothing to point at — not every flow
 * shape produces one, and that is a legitimate state, not a bug.
 */
function RunOutputSection({ runId, ready }: { runId: string; ready: boolean }) {
  const output = useQuery({
    queryKey: ['run-output', runId],
    queryFn: () => getRunOutput(runId),
    enabled: ready,
  });
  if (!ready) return null;
  if (output.isLoading) return null;
  const ports = output.data ? Object.entries(output.data.ports) : [];
  if (output.isError || ports.length === 0) return null;

  return (
    <Section
      className="mt-6"
      title="Output"
      description="What this run produced."
    >
      <div className="p-5">
        {ports.map(([port, portItems]) => (
          <div key={port} className={port === 'main' && ports.length === 1 ? '' : 'mt-2'}>
            {!(port === 'main' && ports.length === 1) && (
              <p className="text-sm font-semibold text-ink-2">
                {port} → {portItems.length} item{portItems.length === 1 ? '' : 's'}
              </p>
            )}
            <pre className="mt-1 overflow-x-auto rounded bg-surface-2 p-2 font-mono text-xs leading-relaxed text-ink">
              {JSON.stringify(
                portItems.map((item) => item.json),
                null,
                2,
              )}
            </pre>
          </div>
        ))}
      </div>
    </Section>
  );
}

export function RunDetailPage() {
  const { id = '' } = useParams();
  const [picked, setPicked] = useState<string | null>(null);
  // Flips on any stream error, and never back: once we have fallen back to
  // polling, staying there is cheaper than flapping between the two.
  const [streamFailed, setStreamFailed] = useState(false);

  const runQuery = useQuery({
    queryKey: ['run', id],
    queryFn: () => getRun(id),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status && TERMINAL_RUN.has(status) ? false : POLL_MS;
    },
  });
  const terminal = TERMINAL_RUN.has(runQuery.data?.status ?? '');

  /* The shell owns the header; `back` is what makes its bar the "Runs › …"
     breadcrumb, which is why this page renders no in-page one. A run has no
     name of its own, so the flow it ran is the closest thing to one — the
     same label the in-page hero carries. Declared after `runQuery` because it
     reads from it. */
  usePageHeader({ title: runQuery.data?.flow_name || 'Run Details', icon: Gauge, back: '/runs' });

  const stepsQuery = useQuery({
    queryKey: ['run-steps', id],
    queryFn: () => getRunSteps(id),
    // The stream drives refetches while it is healthy; polling is the fallback.
    refetchInterval: terminal || !streamFailed ? false : POLL_MS,
  });
  // The run can flip terminal between two step polls; fetch the final rows.
  const refetchSteps = stepsQuery.refetch;
  const refetchRun = runQuery.refetch;
  useEffect(() => {
    if (terminal) void refetchSteps();
  }, [terminal, refetchSteps]);

  // P0: a person can stop a run — the engine already modelled `cancelled`,
  // this is what lets someone actually ask for it. Fire-and-poll, not
  // fire-and-forget: cancelling is a request, so the badge only flips once
  // the run's own status says so.
  const [confirmingStop, setConfirmingStop] = useState(false);
  const cancel = useMutation({
    mutationFn: () => cancelRun(id),
    /* Close on success only. The old inline popover could close on *settled*
       because its error rendered outside it, beside the trigger; the dialog
       carries its own error, so closing on failure would take the explanation
       with it and leave the run looking untouched. */
    onSuccess: () => setConfirmingStop(false),
    onSettled: () => void refetchRun(),
  });

  // OB-T6: one fetch per run, sliced per step in the panel. Pre-feature runs
  // and runs with no agent steps simply come back empty — never an error.
  const traceQuery = useQuery({
    queryKey: ['run-events', id],
    queryFn: () => getRunEvents(id),
    refetchInterval: terminal ? false : POLL_MS * 3,
  });
  const refetchTrace = traceQuery.refetch;

  const onStreamEvent = useCallback(
    (data: unknown) => {
      const name =
        typeof data === 'object' && data !== null && 'event' in data
          ? (data as { event?: unknown }).event
          : undefined;
      if (typeof name !== 'string') return;
      // Token deltas are the chat surface's business, not this page's.
      if (STEP_EVENTS.has(name)) {
        void refetchSteps();
        if (name === 'run_complete' || name === 'run_failed') void refetchRun();
      } else if (name === 'awaiting_human' || name === 'human_message') {
        // The gate parked or was answered: the run row's status and the trace
        // frame the banner is built from both moved.
        void refetchRun();
        void refetchTrace();
      } else if (name === 'usage') {
        void refetchRun();
      }
    },
    [refetchSteps, refetchRun, refetchTrace],
  );

  useRunStream(terminal ? null : id, {
    onEvent: onStreamEvent,
    onTerminal: () => {
      void refetchRun();
      void refetchSteps();
    },
    onError: () => setStreamFailed(true),
    enabled: !terminal && !streamFailed,
  });

  // OB2-T14: empty unless this workspace exports to a platform whose trace page
  // can be addressed. `retry: false` because the common non-answer is a 404
  // (the operator never enabled workspace export) and retrying it is noise.
  const traceLinksQuery = useQuery({
    queryKey: ['run-trace-links', id],
    queryFn: () => listRunTraceLinks(id),
    retry: false,
    staleTime: 60_000,
  });

  const manifestsQuery = useQuery({
    queryKey: ['node-types'],
    queryFn: () => api<{ items: NodeManifest[] }>('/api/node-types'),
    staleTime: 5 * 60_000,
  });
  const manifests = new Map(
    (manifestsQuery.data?.items ?? []).map((manifest) => [manifest.name, manifest]),
  );

  if (runQuery.isLoading) {
    /* Same frame and wrapper as the loaded page, so the swap cannot reflow.
       This page is read-only with no measurable rail content, so per the
       detail-page skill's zone 4 it is a single column inside the wrapper —
       no `DETAIL_GRID`. That is conformance, not an exception. */
    return (
      <div className={DETAIL_PAGE_FRAME}>
        <div className={DETAIL_PAGE_WRAPPER}>
          <div className="flex flex-col gap-3">
            <Skeleton className="h-4 w-40" />
            <Skeleton className="h-8 w-72" />
          </div>
          <Skeleton className="h-24 w-full rounded" />
          <Skeleton className="h-64 w-full rounded" />
          <Skeleton className="h-40 w-full rounded" />
        </div>
      </div>
    );
  }
  if (runQuery.isError || !runQuery.data) {
    return (
      <div className="p-8 text-sm text-danger-ink">
        Couldn’t load this run — it may belong to another workspace.
      </div>
    );
  }

  const run = runQuery.data;
  const steps = stepsQuery.data?.items ?? [];
  const usage = runUsage(run, steps);
  const traceEvents = traceQuery.data?.items ?? [];
  const traceLinks = Array.isArray(traceLinksQuery.data) ? traceLinksQuery.data : [];
  const pending = pendingApproval(run, traceEvents);
  const stepLabel = (step: StepOut) =>
    manifests.get(step.node_type)?.display_name ?? step.node_type;
  const selected = (picked && steps.find((step) => step.node_id === picked)) || autoPickStep(steps);
  const failedIndex = steps.findIndex((step) => step.status === 'failed');
  // T3.2: null unless the run row carries a classified failure — a cancel's
  // reason lives in the same column and is not a fault to assign blame for.
  const failure = run.status === 'failed' ? parseRunFailure(run.error) : null;
  /* Loop ramp: how many items the failed step was working through, read off
     that step's own error bag. The failed `run_steps` row is the only place
     that count exists — the run row records which node failed, never how much
     it was carrying — and a run from before the field simply has none, which
     reads as "no hint" rather than as "zero items". */
  const failedItems = Number(steps[failedIndex]?.error?.input_items);
  const progressDetail =
    run.status === 'running' || run.status === 'queued'
      ? 'still working…'
      : run.status === 'awaiting_human'
        ? 'waiting on your decision'
        : failedIndex >= 0
          ? `stopped at step ${failedIndex + 1}`
          : 'all steps finished';

  return (
    <div className={DETAIL_PAGE_FRAME}>
      <div className={DETAIL_PAGE_WRAPPER}>
      <PageHeader
        back={{ to: '/runs', label: 'Runs' }}
        eyebrow={
          <MetaBar
            items={[
              <RunStatusBadge key="status" status={run.status} />,
              /* OB2-T8: what the checks did to this run, next to how it ended —
                 the two are independent, and a blocked run that still succeeded
                 is exactly the case a single badge would misreport. */
              <TrustStatusBadge key="trust" status={run.trust_status} />,
              `Started by ${startedByLabel(run)}`,
              formatTimestamp(run.created_at),
              <span key="id" className="font-mono">
                run_{run.id.slice(0, 8)}
              </span>,
            ]}
          />
        }
        title={run.flow_name}
        actions={
          <>
            {/* P0: a runaway or simply wrong run can now be stopped — only
                while it is still live; a terminal run has nothing left to ask
                Temporal to cancel. */}
            {/* A `ConfirmDialog`, not the inline popover this had: that one
                grew inside the action cluster and pushed everything beside it
                sideways as it appeared, and it trapped no focus, so the
                destructive button it revealed was reachable by a Tab that had
                no idea a question had been asked. */}
            {!terminal && (
              <Button
                variant="danger"
                size="sm"
                icon={<CircleStop className="h-4 w-4" aria-hidden />}
                onClick={() => setConfirmingStop(true)}
              >
                Stop run
              </Button>
            )}
            {/* OB2-T14: only the platforms this workspace actually exports to,
                and only where the vendor's trace page can be addressed — the
                server answers with an empty list otherwise, and nothing
                renders. */}
            {traceLinks.map((link) => (
              <a
                key={link.connector_id}
                href={link.url}
                target="_blank"
                rel="noreferrer noopener"
                className={buttonClass({ variant: 'ghost' })}
              >
                <ExternalLink className="h-4 w-4" aria-hidden />
                Open in {link.name}
              </a>
            ))}
            {/* A5: with the run, not just the workflow. This link used to drop
                it, so the editor fell through to "the flow's latest run" — and
                a reader who arrived from *this* run was shown another one,
                with nothing saying so. */}
            <Link
              to={`/flows/${run.flow_id}/edit?run=${run.id}`}
              className={buttonClass({ variant: 'secondary' })}
            >
              <GitBranch className="h-4 w-4" aria-hidden />
              Open workflow
            </Link>
          </>
        }
      />

      <StatStrip>
        <Stat k="Progress" v={`${steps.length} step${steps.length === 1 ? '' : 's'}`} d={progressDetail} />
        <Stat
          k="Duration"
          v={formatDuration(runDurationMs(run))}
          d={run.status === 'running' ? 'and counting' : 'from start to finish'}
        />
        <Stat
          k="Usage"
          v={formatUsd(usage.cost)}
          d={usage.tokens > 0 ? `${formatTokens(usage.tokens)} tokens` : 'no model calls'}
        />
        <Stat k="Version" v={run.flow_version === 0 ? 'Draft' : `v${run.flow_version}`} d="what this run executed" />
      </StatStrip>

      {pending && (
        <ApprovalBanner
          runId={run.id}
          pending={pending}
          onAnswered={() => {
            void refetchRun();
            void refetchSteps();
            void refetchTrace();
          }}
        />
      )}

      {/* Above the timeline, because "whose fault was this" is the question a
          reader arrives with — the steps answer "where", which only matters
          once they know the run was not theirs to fix (or that it was). */}
      {failure && (
        <RunFailureBanner
          failure={failure}
          flowId={run.flow_id}
          runId={run.id}
          // D-E8: only ever populated by a deployment that set
          // `TAMTREE_SHOW_ERROR_DETAILS`; elsewhere the API does not send it.
          details={run.error_details}
          inputItems={Number.isFinite(failedItems) ? failedItems : undefined}
        />
      )}

      <ConfirmDialog
        isOpen={confirmingStop}
        title="Stop this run?"
        description="Temporal cancels it where it stands. Steps that already finished keep their output; nothing after this point runs."
        confirmLabel="Stop"
        danger
        isConfirming={cancel.isPending}
        // The server's own words when it can be specific — a 409 here means
        // the run finished underneath the request, which is worth saying.
        error={
          cancel.isError
            ? cancel.error instanceof Error
              ? cancel.error.message
              : 'Couldn’t stop this run.'
            : null
        }
        onClose={() => setConfirmingStop(false)}
        onConfirm={() => cancel.mutate()}
      />

      <RunOutputSection runId={run.id} ready={run.status === 'succeeded'} />

      {steps.length > 0 && (
        <Section
          className="mt-6"
          title="Where the time went"
          description="Each bar is one step, to scale."
        >
          <RunTimeline
            steps={steps}
            label={stepLabel}
            selectedNodeId={selected?.node_id ?? null}
            onSelect={setPicked}
          />
        </Section>
      )}

      {/* A crew run records no steps — a crew flow only runs through a
          conversation, and a crew segment writes no StepRecord — so its trace
          has no step to hang off. Without this the agent's whole story would
          be unreachable for exactly the runs it was written for. */}
      {steps.length === 0 && traceEvents.length > 0 && (
        <Section
          className="mt-6"
          title="What the agent did"
          description="This run worked as one agent rather than as steps."
        >
          <div className="p-5">
            <AgentTracePanel
              runId={run.id}
              step={null}
              events={traceEvents}
              loading={traceQuery.isLoading}
              standalone
            />
          </div>
        </Section>
      )}

      <div className="mt-6 grid items-start gap-4 lg:grid-cols-[1.1fr_0.9fr]">
        <Section title="What happened, step by step" description="Click a step for its output.">
          {steps.length === 0 && (
            <p className="px-6 py-6 text-sm text-ink-3">
              {!terminal
                ? 'Waiting for the first step…'
                : traceEvents.length > 0
                  ? // Not an absence to explain away: this run genuinely had no
                    // steps, and its story is in the panel above.
                    'This run worked as a single agent — see what it did above.'
                  : 'No steps were recorded for this run.'}
            </p>
          )}
          <div data-testid="step-list">
            {steps.map((step, index) => {
              const manifest = manifests.get(step.node_type);
              const tile = manifest ? tileFor(manifest) : KIND_TILE.action;
              const isSelected = selected?.node_id === step.node_id && step.node_id != null;
              return (
                <button
                  key={`${step.step_index}-${step.node_id ?? index}`}
                  type="button"
                  onClick={() => step.node_id && setPicked(step.node_id)}
                  className={cn(
                    'flex w-full items-center gap-3 border-b border-line px-6 py-3 text-left last:border-b-0 hover:bg-surface-2',
                    isSelected && 'bg-surface-2',
                  )}
                >
                  <span
                    className="flex size-7 shrink-0 items-center justify-center rounded text-sm"
                    style={tileStyle(tile)}
                  >
                    {tile.glyph}
                  </span>
                  <span className="min-w-0 grow">
                    <span className="block text-sm font-medium text-ink">
                      {index + 1} · {manifest?.display_name ?? step.node_type}
                    </span>
                    <span className="block truncate font-mono text-sm text-ink-3">
                      {step.node_id ?? '—'}
                    </span>
                    <StepUsage step={step} />
                  </span>
                  <span className="flex shrink-0 items-center gap-2.5">
                    <span className="tabular-nums text-sm text-ink-3">
                      {formatDuration(step.duration_ms)}
                    </span>
                    <RunStatusBadge status={step.status} />
                  </span>
                </button>
              );
            })}
          </div>
        </Section>

        {selected ? (
          <StepInspector
            runId={run.id}
            step={selected}
            index={steps.indexOf(selected)}
            displayName={manifests.get(selected.node_type)?.display_name ?? selected.node_type}
            traceEvents={traceEvents}
            traceLoading={traceQuery.isLoading}
          />
        ) : (
          <div className="rounded border border-dashed border-line-2 bg-surface p-6 text-center text-sm text-ink-3">
            Select a step to see its output.
          </div>
        )}
      </div>
      </div>
    </div>
  );
}
