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
 *
 * **The one test control on the toolbar (evals-only test data).** It also
 * took over what the separate "Test with" button did, so there is a single
 * flask to open: the trigger names the picked case, the list's first row is
 * "No test case" (a run with no test data), each case says when it doesn't fit
 * the workflow (picking one explains and links to the Evals page), and
 * **Manage tests…** opens the suite there. Cases are made and edited on the
 * Evals page only.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, ChevronDown, FlaskConical, ListChecks, Loader2, Play } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router';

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
import { issuesBadge } from '../../lib/case-issues';
import { CaseUnfitDialog } from '../CaseUnfitDialog';
import { flowSuitesKey } from '../TestWithMenu';
import { shortRunId } from '../use-editor-run';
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
  const navigate = useNavigate();
  const { selection, chooseCase, clear } = useTestWith();
  // A picked case that no longer fits the workflow says so at once (K7).
  const [unfit, setUnfit] = useState<string | null>(null);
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

  const ownCases = own?.cases ?? [];
  const running = start.isPending || evalRunId !== null;
  /* Before a run this session, the cases' last verdicts say what they ran on
     when they agree; a mix is left unlabelled for the list and named per case. */
  const lastVersions = new Set(
    ownCases.flatMap((testCase) => (testCase.last ? [testCase.last.flow_version] : [])),
  );
  const shownOn = ranOn ?? (lastVersions.size === 1 ? [...lastVersions][0] : null);
  const rows = ownCases.map((testCase) => {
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
  const pickedCase =
    selection.kind === 'case' ? ownCases.find((testCase) => testCase.id === selection.caseId) : undefined;
  const unfitCase = ownCases.find((testCase) => testCase.id === unfit);
  /* Nothing picked is just "Tests"; a picked case or run is named, so the
     button says what a run will start with. */
  const picked =
    selection.kind === 'case'
      ? (pickedCase?.name || 'Test case')
      : selection.kind === 'run'
        ? `Run #${shortRunId(selection.runId)}`
        : null;
  const choose = (testCase: (typeof ownCases)[number]) => {
    chooseCase(testCase.id);
    if ((testCase.issues?.length ?? 0) > 0) setUnfit(testCase.id);
  };

  return (
    <>
    <Popover>
      <PopoverTrigger asChild>
        <Button
          variant="ghost"
          size="sm"
          data-testid="tests-menu"
          aria-label={`Tests: ${ownCases.length} case${ownCases.length === 1 ? '' : 's'}${
            state === 'failed' ? `, ${failed} failing` : state === 'passed' ? ', all passing' : ''
          }${picked ? `, testing with ${picked}` : ''}`}
        >
          <FlaskConical className="h-4 w-4" aria-hidden />
          Tests
          {picked && (
            <span className="max-w-[10rem] truncate font-[650] text-brand-ink" data-testid="tests-menu-picked">
              · {picked}
            </span>
          )}
          {(pickedCase?.issues?.length ?? 0) > 0 && (
            <AlertTriangle
              className="h-3.5 w-3.5 text-danger-ink"
              aria-label={issuesBadge(pickedCase?.issues ?? [])}
            />
          )}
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
          {!own || ownCases.length === 0 ? (
            <p className="px-3 py-3 text-sm text-ink-3">
              No test cases yet. Add them on the Evals page, or save a run as a test case.
            </p>
          ) : (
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
              Run all {ownCases.length}
            </Button>
          </div>
          )}
          <ul className="flex max-h-[320px] flex-col overflow-y-auto py-1">
            {ownCases.length > 0 && (
              <li>
                <button
                  type="button"
                  onClick={clear}
                  aria-pressed={selection.kind === 'none'}
                  className={cn(
                    'flex w-full items-start gap-2 px-3 py-2 text-left text-sm hover:bg-hover',
                    selection.kind === 'none' && 'bg-brand-soft',
                  )}
                  data-testid="no-test-case"
                >
                  <span aria-hidden="true" className="mt-px w-3 shrink-0 text-center text-ink-3">
                    –
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className={cn('block font-[650]', selection.kind === 'none' ? 'text-brand-ink' : 'text-ink')}>
                      No test case
                    </span>
                    <span className="block text-xs text-ink-3">Run the draft with no test data</span>
                  </span>
                </button>
              </li>
            )}
            {rows.map(({ testCase, outcome, passed, failure, on }) => {
              const chosen = selection.kind === 'case' && selection.caseId === testCase.id;
              return (
                <li key={testCase.id}>
                  <button
                    type="button"
                    onClick={() => choose(testCase)}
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
                        {(testCase.issues?.length ?? 0) > 0 && (
                          <span className="ml-1.5 text-xs font-normal text-danger-ink">doesn’t fit</span>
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
          {own && (
            <div className="border-t border-line px-3 py-2">
              <button
                type="button"
                onClick={() => navigate(`/evals/${own.suite.id}`)}
                className="flex items-center gap-2 text-sm font-medium text-brand-ink hover:underline"
                data-testid="manage-tests"
              >
                <ListChecks className="h-4 w-4" aria-hidden />
                Manage tests…
              </button>
            </div>
          )}
        </div>
      </PopoverContent>
    </Popover>
    {unfitCase && <CaseUnfitDialog testCase={unfitCase} onClose={() => setUnfit(null)} />}
    </>
  );
}
