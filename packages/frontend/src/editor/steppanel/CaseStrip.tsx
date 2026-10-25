/**
 * Step Workbench 5.3: the flow's tests and **Run all**. The suite runs against
 * the draft as it stands (2.4) by default, or a published version picked in
 * **Run against** (version clarity B7); one result per case: pass/fail, the
 * first failing check, how long it took — and what it ran on. Choosing a case
 * makes it the Test with selection; a failure says where it broke.
 *
 * Workbench redesign L1 (UQ1): this used to be a band along the bottom of the
 * step drawer. The suite is the *flow's*, not the step's, so it now lives on
 * the editor's own toolbar as **Tests ▾** — a button whose dot is the suite's
 * last state, opening a popover with the cases, Run against and Run all.
 * Choosing a case there still sets the step's case chip (the selection is the
 * URL's `?case=`), and a failed case still names its first failing check, now
 * in words under it rather than only in a tooltip.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ChevronDown, FlaskConical, Loader2, Play } from 'lucide-react';
import { useEffect, useState } from 'react';

import { ranOnLabel, RunTargetSelect } from '../../components/evals/RunTargetSelect';
import { Button, Popover, PopoverContent, PopoverTrigger } from '../../components/ui';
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
     when they agree; a mix is left unlabelled for the list and named per case. */
  const lastVersions = new Set(
    own.cases.flatMap((testCase) => (testCase.last ? [testCase.last.flow_version] : [])),
  );
  const shownOn = ranOn ?? (lastVersions.size === 1 ? [...lastVersions][0] : null);
  const rows = own.cases.map((testCase) => {
    const outcome = outcomes[testCase.id];
    return {
      testCase,
      outcome,
      passed: outcome ? outcome.passed : testCase.last?.passed,
      failure: outcome ? firstFailure(outcome) : testCase.last?.first_failure,
      on: outcome ? ranOn : (testCase.last?.flow_version ?? null),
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
      <PopoverContent align="end" className="w-[360px]">
        <div data-testid="case-strip">
          <div className="flex flex-wrap items-center gap-2 border-b border-line px-3 py-2.5">
            {/* The suite's name is the flow's, already on screen; "Tests" is
                what this list is. */}
            <p className="min-w-0 flex-1 text-sm font-semibold text-ink" title={own.suite.name}>
              This flow’s tests
              {shownOn !== null && (
                <span className="ml-1.5 text-xs font-[650] text-ink-3" data-testid="case-strip-ran-on">
                  {ranOnLabel(shownOn)}
                </span>
              )}
            </p>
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
              {running ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
              ) : (
                <Play className="h-4 w-4" aria-hidden />
              )}
              Run all {own.cases.length}
            </Button>
          </div>
          <ul className="flex max-h-[320px] flex-col overflow-y-auto py-1">
            {rows.map(({ testCase, outcome, passed, failure, on }) => {
              const chosen = selection.kind === 'case' && selection.caseId === testCase.id;
              return (
                <li key={testCase.id}>
                  <button
                    type="button"
                    onClick={() => chooseCase(testCase.id)}
                    title={
                      [failure, on !== null && (outcome || testCase.last) ? `Ran ${ranOnLabel(on)}` : null]
                        .filter(Boolean)
                        .join(' — ') || undefined
                    }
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
