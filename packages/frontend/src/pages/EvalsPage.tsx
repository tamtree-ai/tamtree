/**
 * /evals — Evaluations (WS4, evals.html design): plain-language test
 * conversations that keep agents honest. Suites hold cases (written by hand,
 * saved from real runs, or auto-seeded from negative feedback); a suite runs
 * against a published workflow in pretend mode, and — attached as a publish
 * gate (P7.5) — blocks a new version that scores below its threshold.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router';

import { Button } from '../components/ui/button';
import { DialogShell, FIELD_CLASS } from '../components/ui/dialog-shell';
import {
  createEvalCase,
  createEvalSuite,
  deleteEvalCase,
  deleteEvalSuite,
  getEvalRun,
  listEvalCases,
  listEvalRuns,
  listEvalSuites,
  triggerEvalRun,
  updateEvalSuite,
  type EvalAssertion,
  type EvalCase,
  type EvalRun,
  type EvalSuite,
} from '../lib/evals';
import { listFlows, listGates, removeGate, upsertGate, type StudioFlow } from '../lib/flows';
import { formatTimestamp } from '../lib/format';
import { listModelProfiles } from '../lib/models';
import { cn } from '../lib/utils';

const RUN_POLL_MS = 1500;
const TERMINAL_EVAL_RUN = new Set(['succeeded', 'failed']);

/** One assertion as a plain-language clause (evals.html "What must be true"). */
export function assertionClause(assertion: EvalAssertion): string {
  switch (assertion.type) {
    case 'contains':
      return `must say “${assertion.value ?? ''}”`;
    case 'not_contains':
      return `must not say “${assertion.value ?? ''}”`;
    case 'judge':
      return `judged: ${(assertion.rubric ?? '').split('\n')[0]}`;
    default:
      return assertion.type.replaceAll('_', ' ');
  }
}

function sourceLabel(source: string): string {
  if (source === 'run') return 'from a real run';
  if (source === 'feedback') return 'from feedback 👎';
  return 'written by hand';
}

// -- new suite / new case dialogs -------------------------------------------

function NewSuiteDialog({ onClose, onCreated }: { onClose: () => void; onCreated: (s: EvalSuite) => void }) {
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const create = useMutation({
    mutationFn: () => createEvalSuite({ name, description }),
    onSuccess: (suite) => onCreated(suite),
  });
  return (
    <DialogShell
      title="New suite"
      subtitle="A named bundle of checks you can run together and attach as a publish gate."
      onClose={onClose}
    >
      <div className="space-y-3 px-5 py-4">
        <div>
          <label className="mb-1.5 block text-[12.5px] font-semibold text-ink-2" htmlFor="suite-name">
            Name
          </label>
          <input
            id="suite-name"
            className={FIELD_CLASS}
            placeholder="Refund answers"
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </div>
        <div>
          <label className="mb-1.5 block text-[12.5px] font-semibold text-ink-2" htmlFor="suite-desc">
            What does it protect? <span className="font-normal text-ink-3">(optional)</span>
          </label>
          <input
            id="suite-desc"
            className={FIELD_CLASS}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
          />
        </div>
        {create.isError && (
          <p className="text-[12.5px] text-critical-ink">
            {create.error instanceof Error ? create.error.message : 'Couldn’t create the suite.'}
          </p>
        )}
      </div>
      <div className="flex items-center justify-end gap-2 border-t border-hairline px-5 py-3.5">
        <Button variant="ghost" size="sm" onClick={onClose}>
          Cancel
        </Button>
        <Button size="sm" disabled={!name.trim() || create.isPending} onClick={() => create.mutate()}>
          {create.isPending ? 'Creating…' : 'Create suite'}
        </Button>
      </div>
    </DialogShell>
  );
}

interface RuleDraft {
  type: 'contains' | 'not_contains' | 'judge';
  text: string;
}

function NewCaseDialog({ suite, onClose }: { suite: EvalSuite; onClose: () => void }) {
  const queryClient = useQueryClient();
  const [name, setName] = useState('');
  const [message, setMessage] = useState('');
  const [rules, setRules] = useState<RuleDraft[]>([{ type: 'judge', text: '' }]);
  const create = useMutation({
    mutationFn: () => {
      const assertions: EvalAssertion[] = rules
        .filter((rule) => rule.text.trim())
        .map((rule) =>
          rule.type === 'judge'
            ? { type: 'judge', rubric: rule.text, threshold: 3.5 }
            : { type: rule.type, value: rule.text },
        );
      return createEvalCase(suite.id, { name, input: { message }, assertions });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['eval-cases', suite.id] });
      void queryClient.invalidateQueries({ queryKey: ['eval-suites'] });
      onClose();
    },
  });
  const setRule = (index: number, patch: Partial<RuleDraft>) =>
    setRules(rules.map((rule, i) => (i === index ? { ...rule, ...patch } : rule)));

  return (
    <DialogShell
      title="New check"
      subtitle="A test conversation your agent must pass before publishing."
      onClose={onClose}
    >
      <div className="space-y-3 px-5 py-4">
        <div>
          <label className="mb-1.5 block text-[12.5px] font-semibold text-ink-2" htmlFor="case-name">
            Name
          </label>
          <input
            id="case-name"
            className={FIELD_CLASS}
            placeholder="EU order — who pays duties?"
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </div>
        <div>
          <label className="mb-1.5 block text-[12.5px] font-semibold text-ink-2" htmlFor="case-message">
            What does the customer say?
          </label>
          <textarea
            id="case-message"
            rows={3}
            className={FIELD_CLASS}
            value={message}
            onChange={(event) => setMessage(event.target.value)}
          />
          <p className="mt-1 text-[12px] text-ink-3">
            Tip: the best checks come from real runs — open any run and press “Add to eval suite”.
          </p>
        </div>
        <div>
          <p className="mb-1.5 text-[12.5px] font-semibold text-ink-2">
            What must be true about the answer?
          </p>
          <div className="space-y-2">
            {rules.map((rule, index) => (
              <div key={index} className="flex items-center gap-2">
                <select
                  aria-label={`Rule ${index + 1} kind`}
                  className={cn(FIELD_CLASS, 'w-36 shrink-0')}
                  value={rule.type}
                  onChange={(event) => setRule(index, { type: event.target.value as RuleDraft['type'] })}
                >
                  <option value="judge">judged</option>
                  <option value="contains">must say</option>
                  <option value="not_contains">must not say</option>
                </select>
                <input
                  aria-label={`Rule ${index + 1} text`}
                  className={FIELD_CLASS}
                  value={rule.text}
                  onChange={(event) => setRule(index, { text: event.target.value })}
                />
                <button
                  type="button"
                  aria-label={`Remove rule ${index + 1}`}
                  className="text-ink-3 hover:text-ink"
                  onClick={() => setRules(rules.filter((_, i) => i !== index))}
                >
                  ✕
                </button>
              </div>
            ))}
          </div>
          <Button
            variant="ghost"
            size="sm"
            className="mt-2"
            onClick={() => setRules([...rules, { type: 'judge', text: '' }])}
          >
            + Add another rule
          </Button>
          <p className="mt-1 text-[12px] text-ink-3">
            “Judged” rules let an AI grade nuance against your wording.
          </p>
        </div>
        {create.isError && (
          <p className="text-[12.5px] text-critical-ink">
            {create.error instanceof Error ? create.error.message : 'Couldn’t create the check.'}
          </p>
        )}
      </div>
      <div className="flex items-center gap-2 border-t border-hairline px-5 py-3.5">
        <p className="text-[12px] text-ink-3">
          Tests run in pretend mode — no real emails, refunds or messages.
        </p>
        <span className="ml-auto" />
        <Button variant="ghost" size="sm" onClick={onClose}>
          Cancel
        </Button>
        <Button
          size="sm"
          disabled={create.isPending || !rules.some((rule) => rule.text.trim())}
          onClick={() => create.mutate()}
        >
          {create.isPending ? 'Creating…' : 'Create check'}
        </Button>
      </div>
    </DialogShell>
  );
}

// -- suite detail panels ------------------------------------------------------

function CasesCard({ suite }: { suite: EvalSuite }) {
  const queryClient = useQueryClient();
  const [adding, setAdding] = useState(false);
  const cases = useQuery({
    queryKey: ['eval-cases', suite.id],
    queryFn: () => listEvalCases(suite.id),
  });
  const remove = useMutation({
    mutationFn: (caseId: string) => deleteEvalCase(suite.id, caseId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['eval-cases', suite.id] });
      void queryClient.invalidateQueries({ queryKey: ['eval-suites'] });
    },
  });
  const items = cases.data?.items ?? [];

  return (
    <div className="rounded border border-hairline bg-surface shadow-card">
      <div className="flex items-center justify-between border-b border-hairline px-4.5 py-3">
        <h2 className="text-[14.5px] font-[650] text-ink">Test conversations</h2>
        <Button variant="soft" size="sm" onClick={() => setAdding(true)}>
          + New check
        </Button>
      </div>
      {items.length === 0 && !cases.isLoading && (
        <p className="px-4.5 py-6 text-[12.5px] text-ink-3">
          No checks yet. Write one here, or open any run and press “Add to eval suite”.
        </p>
      )}
      <div>
        {items.map((evalCase: EvalCase) => (
          <div
            key={evalCase.id}
            className="flex items-start gap-3 border-b border-hairline px-4.5 py-3 last:border-b-0"
          >
            <div className="min-w-0 grow">
              <p className="text-[13.5px] font-medium text-ink">
                {evalCase.name || 'Untitled check'}
              </p>
              <p className="mt-0.5 text-[12px] text-ink-3">
                {sourceLabel(evalCase.source)}
                {evalCase.source_run_id && (
                  <>
                    {' · '}
                    <Link to={`/runs/${evalCase.source_run_id}`} className="hover:text-ink">
                      see the run
                    </Link>
                  </>
                )}
              </p>
              <p className="mt-1 truncate text-[12.5px] text-ink-2">
                {evalCase.assertions.map(assertionClause).join(' · ') || 'no rules'}
              </p>
            </div>
            <button
              type="button"
              aria-label={`Delete ${evalCase.name || 'check'}`}
              className="shrink-0 text-[12px] text-ink-3 hover:text-critical-ink"
              onClick={() => remove.mutate(evalCase.id)}
            >
              Delete
            </button>
          </div>
        ))}
      </div>
      {adding && <NewCaseDialog suite={suite} onClose={() => setAdding(false)} />}
    </div>
  );
}

function scoreLabel(run: EvalRun): string {
  if (run.status === 'running' || run.status === 'queued') return 'running…';
  if (run.score == null) return run.error ? 'failed' : '—';
  return `${Math.round(run.score * 100)}%`;
}

function RunsCard({ suite }: { suite: EvalSuite }) {
  const queryClient = useQueryClient();
  const [flowId, setFlowId] = useState('');
  const [openedRun, setOpenedRun] = useState<string | null>(null);

  const flows = useQuery({ queryKey: ['flows'], queryFn: () => listFlows() });
  const published = (flows.data?.items ?? []).filter((flow) => flow.published_version > 0);

  const runs = useQuery({
    queryKey: ['eval-runs', suite.id],
    queryFn: () => listEvalRuns(suite.id),
    refetchInterval: (query) =>
      (query.state.data?.items ?? []).some((run) => !TERMINAL_EVAL_RUN.has(run.status))
        ? RUN_POLL_MS
        : false,
  });
  const trigger = useMutation({
    mutationFn: () => triggerEvalRun(suite.id, flowId),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['eval-runs', suite.id] }),
  });
  const detail = useQuery({
    queryKey: ['eval-run', suite.id, openedRun],
    queryFn: () => getEvalRun(suite.id, openedRun ?? ''),
    enabled: openedRun != null,
  });

  const items = runs.data?.items ?? [];

  return (
    <div className="rounded border border-hairline bg-surface shadow-card">
      <div className="flex items-center justify-between gap-2 border-b border-hairline px-4.5 py-3">
        <h2 className="text-[14.5px] font-[650] text-ink">Runs</h2>
        <div className="flex items-center gap-2">
          <select
            aria-label="Workflow to test"
            className={cn(FIELD_CLASS, 'w-52')}
            value={flowId}
            onChange={(event) => setFlowId(event.target.value)}
          >
            <option value="">Choose a workflow…</option>
            {published.map((flow: StudioFlow) => (
              <option key={flow.id} value={flow.id}>
                {flow.name}
              </option>
            ))}
          </select>
          <Button
            variant="soft"
            size="sm"
            disabled={!flowId || suite.case_count === 0 || trigger.isPending}
            onClick={() => trigger.mutate()}
          >
            ▶ Run suite
          </Button>
        </div>
      </div>
      {trigger.isError && (
        <p className="px-4.5 pt-3 text-[12.5px] text-critical-ink">
          {trigger.error instanceof Error ? trigger.error.message : 'Couldn’t start the run.'}
        </p>
      )}
      {items.length === 0 && (
        <p className="px-4.5 py-6 text-[12.5px] text-ink-3">
          Not run yet. Pick a published workflow — tests run in pretend mode, so nothing real
          happens.
        </p>
      )}
      <div>
        {items.map((run) => {
          const flowName = flows.data?.items.find((flow) => flow.id === run.flow_id)?.name;
          const opened = openedRun === run.id;
          return (
            <div key={run.id} className="border-b border-hairline last:border-b-0">
              <button
                type="button"
                className="flex w-full items-center gap-3 px-4.5 py-3 text-left hover:bg-surface-2"
                onClick={() => setOpenedRun(opened ? null : run.id)}
              >
                <span className="min-w-0 grow">
                  <span className="block text-[13px] font-medium text-ink">
                    {flowName ?? 'workflow'} · v{run.flow_version}
                  </span>
                  <span className="block text-[12px] text-ink-3">
                    {formatTimestamp(run.created_at)}
                  </span>
                </span>
                <span
                  className={cn(
                    'shrink-0 tabular-nums text-[13px] font-semibold',
                    run.status === 'failed' || (run.score != null && run.score < 0.9)
                      ? 'text-critical-ink'
                      : 'text-good-ink',
                  )}
                >
                  {scoreLabel(run)}
                </span>
              </button>
              {opened && (
                <div className="space-y-1.5 px-4.5 pb-3">
                  {run.error && <p className="text-[12.5px] text-critical-ink">{run.error}</p>}
                  {detail.isLoading && <p className="text-[12.5px] text-ink-3">Loading…</p>}
                  {(detail.data?.results ?? []).map((outcome) => (
                    <div key={outcome.case_id} className="flex items-start gap-2">
                      <span
                        className={cn(
                          'mt-0.5 shrink-0 rounded-full px-2 py-0.5 text-[11.5px] font-semibold',
                          outcome.passed
                            ? 'bg-good-soft text-good-ink'
                            : 'bg-critical-soft text-critical-ink',
                        )}
                      >
                        {outcome.passed ? '✓ Pass' : '✕ Fail'}
                      </span>
                      <span className="min-w-0">
                        <span className="block text-[12.5px] font-medium text-ink">
                          {outcome.name || outcome.case_id.slice(0, 8)}
                        </span>
                        {outcome.detail && (
                          <span className="block text-[12px] text-ink-3">{outcome.detail}</span>
                        )}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

/** The publish gates this suite is attached to (P7.5; the gate-attach editor
 *  deferred here from the flow editor). One query walks every flow's gates —
 *  workspaces are small enough that N reads beat a new endpoint for now. */
function GatesCard({ suite }: { suite: EvalSuite }) {
  const queryClient = useQueryClient();
  const [flowId, setFlowId] = useState('');
  const [threshold, setThreshold] = useState('90');

  const flows = useQuery({ queryKey: ['flows'], queryFn: () => listFlows() });
  const gated = useQuery({
    queryKey: ['suite-gates', suite.id, flows.data?.items.length ?? 0],
    enabled: flows.data != null,
    queryFn: async () => {
      const all = await Promise.all(
        (flows.data?.items ?? []).map(async (flow) => ({
          flow,
          gates: (await listGates(flow.id)).items,
        })),
      );
      return all
        .map(({ flow, gates }) => ({
          flow,
          gate: gates.find((gate) => gate.suite_id === suite.id),
        }))
        .filter((entry) => entry.gate != null);
    },
  });
  const refresh = () => queryClient.invalidateQueries({ queryKey: ['suite-gates', suite.id] });
  const attach = useMutation({
    mutationFn: () => upsertGate(flowId, suite.id, Number(threshold) / 100),
    onSuccess: () => {
      setFlowId('');
      void refresh();
    },
  });
  const detach = useMutation({
    mutationFn: (gatedFlowId: string) => removeGate(gatedFlowId, suite.id),
    onSuccess: () => void refresh(),
  });

  const rows = gated.data ?? [];
  const available = (flows.data?.items ?? []).filter(
    (flow) => !rows.some((row) => row.flow.id === flow.id),
  );

  return (
    <div className="rounded border border-hairline bg-surface shadow-card">
      <div className="border-b border-hairline px-4.5 py-3">
        <h2 className="text-[14.5px] font-[650] text-ink">Publishing gate</h2>
      </div>
      <div className="space-y-3 px-4.5 py-3.5">
        <p className="text-[12.5px] text-ink-3">
          Workflows gated by this suite can’t publish a version that scores below the bar.
        </p>
        {rows.map(({ flow, gate }) => (
          <div key={flow.id} className="flex items-center gap-2 text-[13px]">
            <span className="min-w-0 grow truncate font-medium text-ink">{flow.name}</span>
            <span className="shrink-0 text-[12.5px] text-ink-3">
              needs ≥ {Math.round((gate?.threshold ?? 0) * 100)}%
            </span>
            <button
              type="button"
              aria-label={`Remove gate on ${flow.name}`}
              className="shrink-0 text-[12px] text-ink-3 hover:text-critical-ink"
              onClick={() => detach.mutate(flow.id)}
            >
              Remove
            </button>
          </div>
        ))}
        {rows.length === 0 && !gated.isLoading && (
          <p className="text-[12.5px] text-ink-3">Not gating any workflow yet.</p>
        )}
        <div className="flex items-center gap-2 border-t border-hairline pt-3">
          <select
            aria-label="Workflow to gate"
            className={cn(FIELD_CLASS, 'min-w-0 grow')}
            value={flowId}
            onChange={(event) => setFlowId(event.target.value)}
          >
            <option value="">Gate a workflow…</option>
            {available.map((flow) => (
              <option key={flow.id} value={flow.id}>
                {flow.name}
              </option>
            ))}
          </select>
          <input
            aria-label="Pass threshold percent"
            type="number"
            min={0}
            max={100}
            className={cn(FIELD_CLASS, 'w-20 shrink-0')}
            value={threshold}
            onChange={(event) => setThreshold(event.target.value)}
          />
          <span className="text-[12.5px] text-ink-3">%</span>
          <Button
            size="sm"
            variant="soft"
            disabled={!flowId || attach.isPending}
            onClick={() => attach.mutate()}
          >
            Attach
          </Button>
        </div>
      </div>
    </div>
  );
}

function SuiteSettings({ suite }: { suite: EvalSuite }) {
  const queryClient = useQueryClient();
  const profiles = useQuery({ queryKey: ['model-profiles'], queryFn: listModelProfiles });
  const patch = useMutation({
    mutationFn: (judge: string | null) => updateEvalSuite(suite.id, { judge_profile_name: judge }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['eval-suites'] }),
  });
  const remove = useMutation({
    mutationFn: () => deleteEvalSuite(suite.id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['eval-suites'] }),
  });

  return (
    <div className="flex items-center gap-3">
      <label className="text-[12.5px] text-ink-3" htmlFor="suite-judge">
        Grading model
      </label>
      <select
        id="suite-judge"
        className={cn(FIELD_CLASS, 'w-56')}
        value={suite.judge_profile_name ?? ''}
        onChange={(event) => patch.mutate(event.target.value || null)}
      >
        <option value="">Workspace default</option>
        {(profiles.data?.items ?? []).map((profile) => (
          <option key={profile.name} value={profile.name}>
            {profile.name}
          </option>
        ))}
      </select>
      <span className="ml-auto" />
      <Button variant="danger" size="sm" disabled={remove.isPending} onClick={() => remove.mutate()}>
        Delete suite
      </Button>
    </div>
  );
}

// -- page ---------------------------------------------------------------------

export function EvalsPage() {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  const suites = useQuery({ queryKey: ['eval-suites'], queryFn: listEvalSuites });
  const items = suites.data?.items ?? [];
  const selected = items.find((suite) => suite.id === selectedId) ?? items[0] ?? null;

  return (
    <div className="p-8">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-xl font-semibold text-ink">Evaluations</h1>
          <p className="mt-1 max-w-2xl text-sm text-ink-3">
            Test conversations that keep your agents honest. Before a new version can go live it
            must pass its checks — like tests for software, but written in plain language.
          </p>
        </div>
        <Button onClick={() => setCreating(true)}>+ New suite</Button>
      </div>

      {items.length === 0 && !suites.isLoading && (
        <div className="mt-8 rounded border border-dashed border-hairline-2 bg-surface p-10 text-center">
          <p className="text-[14px] font-medium text-ink-2">No test suites yet.</p>
          <p className="mx-auto mt-1 max-w-md text-[12.5px] text-ink-3">
            Create one, then add checks by hand or straight from any run’s steps. Attach the suite
            to a workflow as a publishing gate and bad versions can’t ship.
          </p>
        </div>
      )}

      {items.length > 0 && (
        <div className="mt-6 grid items-start gap-4 lg:grid-cols-[0.32fr_0.68fr]">
          <div className="rounded border border-hairline bg-surface shadow-card">
            {items.map((suite) => (
              <button
                key={suite.id}
                type="button"
                onClick={() => setSelectedId(suite.id)}
                className={cn(
                  'flex w-full items-center gap-3 border-b border-hairline px-4 py-3 text-left last:border-b-0 hover:bg-surface-2',
                  selected?.id === suite.id && 'bg-surface-2',
                )}
              >
                <span className="min-w-0 grow">
                  <span className="block truncate text-[13.5px] font-medium text-ink">
                    {suite.name}
                  </span>
                  {suite.description && (
                    <span className="block truncate text-[12px] text-ink-3">
                      {suite.description}
                    </span>
                  )}
                </span>
                <span className="shrink-0 text-[12px] tabular-nums text-ink-3">
                  {suite.case_count} check{suite.case_count === 1 ? '' : 's'}
                </span>
              </button>
            ))}
          </div>

          {selected && (
            <div className="space-y-4">
              <SuiteSettings suite={selected} />
              <CasesCard suite={selected} />
              <div className="grid items-start gap-4 xl:grid-cols-2">
                <RunsCard suite={selected} />
                <GatesCard suite={selected} />
              </div>
            </div>
          )}
        </div>
      )}

      {creating && (
        <NewSuiteDialog
          onClose={() => setCreating(false)}
          onCreated={(suite) => {
            setCreating(false);
            setSelectedId(suite.id);
            void suites.refetch();
          }}
        />
      )}
    </div>
  );
}
