/**
 * test-case-configuration K9: while a test case is loaded in the editor (Test
 * with), the step panel edits **the case's** settings for a step the case
 * keeps its own settings for — not the workflow's. A step the case doesn't keep
 * still edits the workflow, and can be taken into the case ("Keep these
 * settings in the test case"); a kept step can be handed back.
 *
 * Edits are held here and written to the case (one PATCH of its fixture's
 * `overrides`) on the panel's commit boundary — blur, or a discrete control —
 * the same boundary the workflow's own undo history uses.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useRef, useState } from 'react';

import { DEFAULT_CASE_NAME, type FlowCase, flowSuitesKey, getFlowSuites, updateEvalCase } from '../lib/evals';
import { useTestWith } from './use-test-with';

type Overrides = Record<string, Record<string, unknown>>;

export interface CaseStepConfig {
  /** The loaded case, when it is one of this flow's own (null: none loaded). */
  testCase: FlowCase | null;
  /** The settings the loaded case keeps for `step`, or undefined. */
  kept: (step: string) => Record<string, unknown> | undefined;
  /** One setting of a kept step; written on `commit`. */
  set: (step: string, name: string, value: unknown) => void;
  /** Write what `set` holds to the case. */
  commit: () => void;
  /** Take a step into the case with these settings (its settings as they run now). */
  keepStep: (step: string, params: Record<string, unknown>) => void;
  /** Hand a step back to the workflow. */
  releaseStep: (step: string) => void;
  saving: boolean;
  error: string | null;
}

/** Which case Test with has loaded: the chosen one, or the Default case when
 *  nothing is chosen (what a plain Run uses), as `TestWithMenu` reads it. */
export function loadedCase(
  cases: FlowCase[],
  selection: ReturnType<typeof useTestWith>['selection'],
): FlowCase | null {
  if (selection.kind === 'case') return cases.find((c) => c.id === selection.caseId) ?? null;
  if (selection.kind === 'none') return cases.find((c) => c.name === DEFAULT_CASE_NAME) ?? null;
  return null;
}

export function useCaseStepConfig(flowId: string | undefined, enabled: boolean): CaseStepConfig {
  const queryClient = useQueryClient();
  const { selection } = useTestWith();
  const suites = useQuery({
    queryKey: flowSuitesKey(flowId ?? ''),
    queryFn: () => getFlowSuites(flowId as string),
    enabled: Boolean(flowId) && enabled,
  });
  const found = enabled ? loadedCase(suites.data?.own?.cases ?? [], selection) : null;
  const testCase = found?.fixture ? found : null;

  // The case's overrides as edited here, ahead of the server.
  const [local, setLocal] = useState<Overrides | null>(null);
  const dirty = useRef(false);
  const caseId = testCase?.id ?? null;
  useEffect(() => {
    setLocal(null);
    dirty.current = false;
  }, [caseId]);
  const overrides: Overrides = local ?? testCase?.fixture?.overrides ?? {};
  const latest = useRef(overrides);
  latest.current = overrides;

  const save = useMutation({
    mutationFn: async (next: Overrides) => {
      if (!testCase?.fixture) return;
      await updateEvalCase(testCase.suite_id, testCase.id, {
        fixture: { ...testCase.fixture, overrides: next },
      });
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: flowSuitesKey(flowId ?? '') });
      setLocal(null);
    },
  });

  const write = useCallback(
    (next: Overrides) => {
      setLocal(next);
      dirty.current = false;
      save.mutate(next);
    },
    [save],
  );

  const set = useCallback((step: string, name: string, value: unknown) => {
    const next = { ...latest.current, [step]: { ...(latest.current[step] ?? {}), [name]: value } };
    latest.current = next;
    dirty.current = true;
    setLocal(next);
  }, []);

  const commit = useCallback(() => {
    if (dirty.current) write(latest.current);
  }, [write]);

  const keepStep = useCallback(
    (step: string, params: Record<string, unknown>) => write({ ...latest.current, [step]: params }),
    [write],
  );

  const releaseStep = useCallback(
    (step: string) =>
      write(Object.fromEntries(Object.entries(latest.current).filter(([id]) => id !== step))),
    [write],
  );

  const kept = useCallback(
    (step: string) => {
      const params = overrides[step];
      return params && Object.keys(params).length > 0 ? params : undefined;
    },
    [overrides],
  );

  return {
    testCase,
    kept,
    set,
    commit,
    keepStep,
    releaseStep,
    saving: save.isPending,
    error: save.error instanceof Error ? save.error.message : null,
  };
}
