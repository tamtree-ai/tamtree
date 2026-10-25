/**
 * Step Workbench 5.3: the flow's tests and **Run all**. The suite runs against
 * the draft as it stands (2.4), one result per case: pass/fail, the first
 * failing check, how long it took. Choosing a case makes it the Test with
 * selection; a failure says where it broke.
 *
 * Workbench redesign L1 (UQ1): this used to be a band along the bottom of the
 * step drawer. The suite is the *flow's*, not the step's, so it now lives on
 * the editor's own toolbar as **Tests ▾** — a button whose dot is the suite's
 * last state, opening a popover with the cases and Run all. Choosing a case
 * there still sets the step's case chip (the selection is the URL's `?case=`),
 * and a failed case still names its first failing check, now in words under
 * it rather than only in a tooltip.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ChevronDown, FlaskConical, Loader2, Play } from 'lucide-react';
import { useEffect, useState } from 'react';

import { Button, Popover, PopoverContent, PopoverTrigger } from '../../components/ui';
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

/** The suite at a glance, for the button's dot: any failure wins, then a
 *  pass for every case, else nothing to say yet. */
export function suiteState(passes: ReadonlyArray<boolean | undefined>): 'passed' | 'failed' | 'none' {
  if (passes.some((passed) => passed === false)) return 'failed';
  if (passes.length > 0 && passes.every((passed) => passed === true)) return 'passed';
  return 'none';
}

export function TestsMenu({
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
  const rows = own.cases.map((testCase) => {
    const outcome = outcomes[testCase.id];
    return {
      testCase,
      passed: outcome ? outcome.passed : testCase.last?.passed,
      failure: outcome ? firstFailure(outcome) : testCase.last?.first_failure,
    };
  });
  const state = suiteState(rows.map((row) => row.passed));
  const failed = rows.filter((row) => row.passed === false).length;

  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button
          variant="ghost"
          size="sm"
          data-testid="tests-menu"
          aria-label={`Tests: ${own.cases.length} case${own.cases.length === 1 ? '' : 's'}${
            state === 'failed' ? `, ${failed} failing` : state === 'passed' ? ', all passing' : ''
          }`}
        >
          <FlaskConical className="h-4 w-4" aria-hidden />
          Tests
          {running ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin text-ink-3" aria-hidden />
          ) : (
            <span
              aria-hidden
              className={cn(
                'size-2 rounded-full',
                state === 'failed' ? 'bg-danger' : state === 'passed' ? 'bg-good' : 'bg-line-2',
              )}
            />
          )}
          <ChevronDown className="h-3.5 w-3.5 opacity-60" aria-hidden />
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-[340px]">
        <div data-testid="case-strip">
          <div className="flex items-center gap-2 border-b border-line px-3 py-2.5">
            {/* The suite's name is the flow's, already on screen; "Tests" is
                what this list is. */}
            <p className="min-w-0 flex-1 truncate text-sm font-semibold text-ink" title={own.suite.name}>
              This flow’s tests
            </p>
            <Button
              size="sm"
              variant="secondary"
              className="shrink-0"
              disabled={running}
              onClick={() => start.mutate()}
              data-testid="run-all"
            >
              {running ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
              ) : (
                <Play className="h-4 w-4" aria-hidden />
              )}
              Run all {own.cases.length}
            </Button>
          </div>
          <ul className="flex max-h-[320px] flex-col overflow-y-auto py-1">
            {rows.map(({ testCase, passed, failure }) => {
              const chosen = selection.kind === 'case' && selection.caseId === testCase.id;
              return (
                <li key={testCase.id}>
                  <button
                    type="button"
                    onClick={() => chooseCase(testCase.id)}
                    title={failure ?? undefined}
                    aria-pressed={chosen}
                    className={cn(
                      'flex w-full items-start gap-2 px-3 py-2 text-left text-sm hover:bg-hover',
                      chosen && 'bg-brand-soft',
                    )}
                    data-testid="case-chip"
                  >
                    <span
                      aria-hidden="true"
                      className={cn(
                        'mt-px w-3 shrink-0 text-center',
                        passed === undefined ? 'text-ink-3' : passed ? 'text-good-ink' : 'text-danger-ink',
                      )}
                    >
                      {passed === undefined ? '○' : passed ? '✓' : '✗'}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className={cn('block truncate font-[650]', chosen ? 'text-brand-ink' : 'text-ink')}>
                        {testCase.name || 'case'}
                        {testCase.source === 'synthetic' && (
                          <span className="ml-1.5 font-normal text-ink-3">synthetic</span>
                        )}
                      </span>
                      {failure && passed === false && (
                        <span className="mt-0.5 block text-sm leading-snug text-danger-ink">{failure}</span>
                      )}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      </PopoverContent>
    </Popover>
  );
}
