/**
 * Step Workbench 5.3: the flow's tests along the bottom of the drawer, and
 * **Run all**. The suite runs against the draft as it stands (2.4), one result
 * per case: pass/fail, the first failing check, how long it took. Choosing a
 * case makes it the Test with selection; a failure says where it broke.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Loader2, Play } from 'lucide-react';
import { useEffect, useState } from 'react';

import { Button } from '../../components/ui';
import {
  type EvalCaseOutcome,
  getEvalRun,
  getFlowSuites,
  triggerDraftEvalRun,
} from '../../lib/evals';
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
  const [evalRunId, setEvalRunId] = useState<string | null>(null);
  const [outcomes, setOutcomes] = useState<Record<string, EvalCaseOutcome>>({});

  const start = useMutation({
    mutationFn: () => triggerDraftEvalRun(own!.suite.id, flowId, undefined, getDefinition?.()),
    onSuccess: (run) => {
      setOutcomes({});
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

  return (
    <div
      className="pointer-events-auto mt-2 flex min-h-11 items-center gap-2 overflow-x-auto rounded-lg border border-line-2 bg-surface px-3 py-1.5"
      data-testid="case-strip"
    >
      {/* The suite's name is the flow's, already on screen; "Tests" is what
          this row is. */}
      <span className="shrink-0 text-[13px] font-[750] text-ink" title={own.suite.name}>
        Tests
      </span>
      <span className="h-4 w-px shrink-0 bg-line-2" aria-hidden />
      {own.cases.map((testCase) => {
        const outcome = outcomes[testCase.id];
        const passed = outcome ? outcome.passed : testCase.last?.passed;
        const failure = outcome ? firstFailure(outcome) : testCase.last?.first_failure;
        return (
          <button
            key={testCase.id}
            type="button"
            onClick={() => chooseCase(testCase.id)}
            title={failure ?? undefined}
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
      <Button
        size="sm"
        variant="secondary"
        className="ml-auto shrink-0"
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
