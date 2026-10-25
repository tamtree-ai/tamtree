/**
 * Step Workbench 5.3: the flow's tests along the bottom of the drawer, and
 * **Run all**. The suite runs against the draft as it stands (2.4) by default,
 * or a published version picked in **Run against** (version clarity B7); one
 * result per case: pass/fail, the first failing check, how long it took — and
 * what it ran on. Choosing a case makes it the Test with selection; a failure
 * says where it broke.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Loader2, Play } from 'lucide-react';
import { useEffect, useState } from 'react';

import { ranOnLabel, RunTargetSelect } from '../../components/evals/RunTargetSelect';
import { Button } from '../../components/ui';
import {
  type EvalCaseOutcome,
  type EvalTarget,
  getEvalRun,
  getFlowSuites,
  triggerEvalRunOn,
} from '../../lib/evals';
import { getFlow } from '../../lib/flows';
import { cn } from '../../lib/utils';
import { flowSuitesKey } from '../TestWithMenu';
import { useTestWith } from '../use-test-with';

const POLL_MS = 1500;

/** The first failing check of a case, as one line. */
export function firstFailure(outcome: EvalCaseOutcome): string | null {
  if (outcome.passed) return null;
  const failing = outcome.results.find((result) => result.passed === false);
  const detail = failing?.detail ?? outcome.detail;
  return typeof detail === 'string' ? detail : 'failed';
}

export function CaseStrip({
  flowId,
  getDefinition,
}: {
  flowId: string;
  /** The editor's current definition: Run all tests what is on screen. */
  getDefinition?: () => unknown;
}) {
  const queryClient = useQueryClient();
  const { selection, chooseCase } = useTestWith();
  const suites = useQuery({ queryKey: flowSuitesKey(flowId), queryFn: () => getFlowSuites(flowId) });
  const own = suites.data?.own;
  const flow = useQuery({ queryKey: ['flow', flowId], queryFn: () => getFlow(flowId) });
  const liveVersion = flow.data?.published_version ?? 0;
  /* A flow's own cases default to the draft — they are how its author checks
     an edit (B7, settled 2026-10-25). */
  const [target, setTarget] = useState<EvalTarget>('draft');
  const [evalRunId, setEvalRunId] = useState<string | null>(null);
  const [outcomes, setOutcomes] = useState<Record<string, EvalCaseOutcome>>({});
  /* What the results on screen ran on (0 = the draft). */
  const [ranOn, setRanOn] = useState<number | null>(null);

  const start = useMutation({
    mutationFn: () =>
      triggerEvalRunOn(own!.suite.id, flowId, target, {
        definition: target === 'draft' ? getDefinition?.() : undefined,
      }),
    onSuccess: (run) => {
      setOutcomes({});
      setRanOn(run.flow_version ?? null);
      setEvalRunId(run.id);
    },
  });

  const run = useQuery({
    queryKey: ['eval-run', own?.suite.id, evalRunId],
    queryFn: () => getEvalRun(own!.suite.id, evalRunId!),
    enabled: Boolean(own && evalRunId),
    refetchInterval: (query) =>
      query.state.data && ['succeeded', 'failed'].includes(query.state.data.status) ? false : POLL_MS,
  });

  useEffect(() => {
    const detail = run.data;
    if (!detail || !['succeeded', 'failed'].includes(detail.status)) return;
    setOutcomes(Object.fromEntries(detail.results.map((outcome) => [outcome.case_id, outcome])));
    setEvalRunId(null);
    void queryClient.invalidateQueries({ queryKey: flowSuitesKey(flowId) });
  }, [run.data, flowId, queryClient]);

  if (!own || own.cases.length === 0) return null;
  const running = start.isPending || evalRunId !== null;
  /* Before a run this session, the cases' last verdicts say what they ran on
     when they agree; a mix is left unlabelled per strip and named per chip. */
  const lastVersions = new Set(
    own.cases.flatMap((testCase) => (testCase.last ? [testCase.last.flow_version] : [])),
  );
  const shownOn = ranOn ?? (lastVersions.size === 1 ? [...lastVersions][0] : null);

  return (
    <div
      className="pointer-events-auto mt-2 flex min-h-11 items-center gap-2 overflow-x-auto rounded-lg border border-line-2 bg-surface px-3 py-1.5"
      data-testid="case-strip"
    >
      {/* The suite's name is the flow's, already on screen; "Tests" is what
          this row is. */}
      <span className="shrink-0 text-sm font-[750] text-ink" title={own.suite.name}>
        Tests
      </span>
      {shownOn !== null && (
        <span className="shrink-0 text-xs font-[650] text-ink-3" data-testid="case-strip-ran-on">
          {ranOnLabel(shownOn)}
        </span>
      )}
      <span className="h-4 w-px shrink-0 bg-line-2" aria-hidden />
      {own.cases.map((testCase) => {
        const outcome = outcomes[testCase.id];
        const passed = outcome ? outcome.passed : testCase.last?.passed;
        const failure = outcome ? firstFailure(outcome) : testCase.last?.first_failure;
        const on = outcome ? ranOn : (testCase.last?.flow_version ?? null);
        return (
          <button
            key={testCase.id}
            type="button"
            onClick={() => chooseCase(testCase.id)}
            title={
              [failure, on !== null && (outcome || testCase.last) ? `Ran ${ranOnLabel(on)}` : null]
                .filter(Boolean)
                .join(' — ') || undefined
            }
            className={cn(
              'flex shrink-0 items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-[650]',
              selection.kind === 'case' && selection.caseId === testCase.id
                ? 'border-brand bg-brand-soft text-brand-ink'
                : 'border-line-2 text-ink-2 hover:border-line-strong hover:text-ink',
            )}
            data-testid="case-chip"
          >
            <span
              aria-hidden="true"
              className={passed === undefined ? 'text-ink-3' : passed ? 'text-good-ink' : 'text-danger-ink'}
            >
              {passed === undefined ? '○' : passed ? '✓' : '✗'}
            </span>
            {testCase.name || 'case'}
            {testCase.source === 'synthetic' && <span className="text-ink-3">synthetic</span>}
          </button>
        );
      })}
      <span className="ml-auto" />
      {liveVersion > 0 && (
        <RunTargetSelect
          flowId={flowId}
          liveVersion={liveVersion}
          value={target}
          onChange={setTarget}
          className="h-8 w-28 shrink-0"
        />
      )}
      <Button
        size="sm"
        variant="secondary"
        className="shrink-0"
        disabled={running}
        onClick={() => start.mutate()}
        data-testid="run-all"
      >
        {running ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> : <Play className="h-4 w-4" aria-hidden />}
        Run all {own.cases.length}
      </Button>
    </div>
  );
}
