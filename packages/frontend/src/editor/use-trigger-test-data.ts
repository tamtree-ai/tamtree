/**
 * Step Workbench O14: the trigger's test data has one home — the **Test with**
 * selection.
 *
 * It used to have two: the draft's pin on the trigger, and the selected test
 * case's `fixture.trigger`. The planner quietly preferred one over the other,
 * so the trigger card could show a payload that a test did not use. n8n, Zapier
 * and Make each have exactly one answer to "what does the trigger hand on in a
 * test" (see the step-workbench plan, 07 "O14"), and this is ours:
 *
 * - **A case is selected** (or, with nothing selected, the flow's **Default**
 *   case): its trigger items are the test data, and editing them edits the case.
 * - **Nothing is selected and there is no Default case yet**: the first data
 *   entered creates the Default case.
 * - **A past run is selected**: its recorded trigger output is shown. A run
 *   can't be edited, so editing saves a **new** case and selects it (Zapier's
 *   rule). The same goes for a case from another flow's gate suite.
 *
 * Draft trigger pins are moved into the Default case on load (`FlowCanvas`,
 * 6.2), so nothing reads them here.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback } from 'react';

import {
  createFlowCase,
  DEFAULT_CASE_NAME,
  type FlowCase,
  type FlowFixture,
  flowSuitesKey,
  getFlowSuites,
  pinsToDefaultCase,
  updateEvalCase,
} from '../lib/evals';
import { getNodeOutput } from '../lib/flows';
import { clearStepData } from './steppanel/flow-data';
import type { PinnedItem } from './types';
import { effectiveSelection } from './use-default-case';
import { useTestWith } from './use-test-with';

export type TriggerTestDataKind = 'case' | 'run' | 'none';

export interface TriggerTestData {
  /** Where the data shown comes from. */
  kind: TriggerTestDataKind;
  /** The case's name (`Default` included), when `kind` is `case`. */
  caseName?: string;
  /** True when the case is the flow's Default, in use because nothing is selected. */
  isDefault: boolean;
  /** The past run, when `kind` is `run`. */
  runId?: string;
  items: PinnedItem[];
  /** False while a selected case or run is still loading. */
  ready: boolean;
  /** A change can't edit this source in place and saves a new case instead. */
  savesNewCase: boolean;
  /** Write the trigger's test data; `null` clears it. Resolves once stored. */
  save: (items: PinnedItem[] | null) => Promise<void>;
  saving: boolean;
  error: string | null;
}

/** The case's fixture with the trigger's items replaced. */
export function withTriggerItems(
  fixture: FlowFixture | null | undefined,
  triggerId: string,
  items: PinnedItem[],
): FlowFixture {
  return {
    ...(fixture ?? { v: 1, scope: { kind: 'flow' } }),
    v: 1,
    trigger: {
      node: fixture?.trigger?.node ?? triggerId,
      items: items as unknown as Array<Record<string, unknown>>,
    },
  };
}

/** The name a run's edited data is saved under. */
export const caseNameFromRun = (runId: string) => `From run #${runId.slice(-6)}`;

export function useTriggerTestData(
  flowId: string | undefined,
  triggerId: string | undefined,
): TriggerTestData {
  const queryClient = useQueryClient();
  const { selection: chosen, chooseCase } = useTestWith();
  const suites = useQuery({
    queryKey: flowSuitesKey(flowId ?? ''),
    queryFn: () => getFlowSuites(flowId!),
    enabled: Boolean(flowId),
  });
  const own = suites.data?.own;
  const defaultCase = own?.cases.find((testCase) => testCase.name === DEFAULT_CASE_NAME);
  const selection = effectiveSelection(chosen, defaultCase);

  let testCase: FlowCase | undefined;
  let ownCase = false;
  if (selection.kind === 'case') {
    testCase = own?.cases.find((candidate) => candidate.id === selection.caseId);
    ownCase = Boolean(testCase);
    testCase ??= (suites.data?.gates ?? [])
      .flatMap((suite) => suite.cases)
      .find((candidate) => candidate.id === selection.caseId);
  }
  const runId = selection.kind === 'run' ? selection.runId : undefined;
  const runOutput = useQuery({
    queryKey: ['node-output', runId, triggerId],
    queryFn: () => getNodeOutput(runId!, triggerId!),
    enabled: Boolean(runId && triggerId),
    retry: false,
  });

  const items: PinnedItem[] =
    selection.kind === 'case'
      ? ((testCase?.fixture?.trigger?.items ?? []) as unknown as PinnedItem[])
      : selection.kind === 'run'
        ? ((runOutput.data?.ports?.['main'] ?? []) as unknown as PinnedItem[])
        : [];
  const savesNewCase = selection.kind === 'run' || (selection.kind === 'case' && !ownCase);

  const write = useMutation({
    mutationFn: async (next: PinnedItem[] | null) => {
      if (!flowId || !triggerId) return;
      const nextItems = next ?? [];
      if (selection.kind === 'case' && testCase && ownCase) {
        await updateEvalCase(testCase.suite_id, testCase.id, {
          fixture: withTriggerItems(testCase.fixture, triggerId, nextItems),
        });
      } else if (savesNewCase) {
        const created = await createFlowCase(flowId, {
          name:
            selection.kind === 'run'
              ? caseNameFromRun(selection.runId)
              : `${testCase?.name ?? 'Test case'} (edited)`,
          source: 'manual',
          fixture: withTriggerItems(
            selection.kind === 'case' ? testCase?.fixture : undefined,
            triggerId,
            nextItems,
          ),
        });
        chooseCase(created.id);
      } else {
        // Nothing selected and no Default case yet: the first data makes it.
        await pinsToDefaultCase(flowId, {
          pins: { [triggerId]: nextItems as unknown as Array<Record<string, unknown>> },
          triggers: [triggerId],
        });
      }
    },
    onSuccess: async () => {
      // Session outputs were computed from the old data; they would outrank it.
      clearStepData();
      await queryClient.invalidateQueries({ queryKey: flowSuitesKey(flowId ?? '') });
    },
  });

  const save = useCallback(
    async (next: PinnedItem[] | null) => {
      await write.mutateAsync(next);
    },
    [write],
  );

  return {
    kind: selection.kind,
    caseName: testCase?.name,
    isDefault: chosen.kind === 'none' && selection.kind === 'case',
    runId,
    items,
    ready: selection.kind === 'run' ? !runOutput.isLoading : !suites.isLoading,
    savesNewCase,
    save,
    saving: write.isPending,
    error: write.error instanceof Error ? write.error.message : write.error ? 'Couldn’t save the test data' : null,
  };
}
