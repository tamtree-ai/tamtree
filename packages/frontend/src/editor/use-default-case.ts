/**
 * Step Workbench 6.2 (D12): with nothing chosen in Test with, the flow's
 * **Default** test case is the data — the step pins it absorbed are its mocks.
 */
import { useQuery } from '@tanstack/react-query';

import { DEFAULT_CASE_NAME, type FlowCase, flowSuitesKey, getFlowSuites } from '../lib/evals';
import type { TestWithSelection } from './use-test-with';

export function useDefaultCase(flowId: string | undefined): FlowCase | undefined {
  const suites = useQuery({
    queryKey: flowSuitesKey(flowId ?? ''),
    queryFn: () => getFlowSuites(flowId!),
    enabled: Boolean(flowId),
  });
  return suites.data?.own?.cases.find((testCase) => testCase.name === DEFAULT_CASE_NAME);
}

/** The selection a run uses: the explicit one, else the Default case. */
export function effectiveSelection(
  selection: TestWithSelection,
  defaultCase: FlowCase | undefined,
): TestWithSelection {
  if (selection.kind !== 'none' || !defaultCase) return selection;
  return { kind: 'case', caseId: defaultCase.id };
}
