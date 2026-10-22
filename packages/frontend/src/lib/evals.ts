/**
 * Eval suites client (P7.3–P7.7): suites/cases CRUD, seeding a case from a
 * run (optionally from one step's output via `node_id`), triggering suite
 * runs and reading their per-case results, and the P7.6 online-quality
 * sampling settings. Field names mirror the server's Pydantic models.
 */

import { api } from './api';

export interface EvalSuite {
  id: string;
  name: string;
  description: string;
  judge_profile_name: string | null;
  case_count: number;
  /** 'standard' | 'policy_compliance' — a policy suite is what the publish
   *  gate auto-attaches once the workspace has a mandatory policy (P7.5).
   *  An empty suite is skipped by the gate, so `case_count` matters too. */
  kind: string;
  /** Step Workbench 2.1: set on a flow's own `flow_tests` suite. */
  flow_id?: string | null;
}

export interface EvalCase {
  id: string;
  suite_id: string;
  name: string;
  input: Record<string, unknown>;
  assertions: EvalAssertion[];
  weight: number;
  source: string;
  source_run_id: string | null;
  /** Step Workbench 2.2: a workflow case's data (null for a conversation case). */
  fixture?: FlowFixture | null;
  /** Step ids the fixture names that the flow no longer has. */
  stale?: string[];
}

/** Step Workbench 2.2: `FlowFixture` v1 (server `tamtree_evals.fixture`). */
export interface FlowFixture {
  v: 1;
  scope: { kind: 'flow' | 'step' | 'from'; node?: string | null };
  trigger?: { node?: string | null; items: Array<Record<string, unknown>> } | null;
  mocks?: Record<string, { port: string; items: Array<Record<string, unknown>> }>;
  variables?: Record<string, unknown>;
  /** Step settings this case runs with instead of the flow's: `{step: {param: value}}`. */
  overrides?: Record<string, Record<string, unknown>>;
  live?: string[];
}

/** The WS4 catalog is wider (12 types); the UI builder writes these three
 *  and renders any other type read-only by its `type` tag. */
export interface EvalAssertion {
  type: string;
  value?: string;
  rubric?: string;
  threshold?: number;
  [key: string]: unknown;
}

export interface EvalRun {
  id: string;
  suite_id: string;
  flow_id: string;
  flow_version: number;
  status: string;
  score: number | null;
  error: string | null;
  created_at: string;
  completed_at: string | null;
}

/** One case's verdict inside `EvalRunDetail.results` (engine `EvalCaseOutcome`). */
export interface EvalCaseOutcome {
  case_id: string;
  run_id: string | null;
  name: string;
  passed: boolean;
  weight: number;
  detail: string | null;
  results: Record<string, unknown>[];
}

export interface EvalRunDetail extends EvalRun {
  results: EvalCaseOutcome[];
}

export const listEvalSuites = () => api<{ items: EvalSuite[] }>('/api/eval-suites');

export const createEvalSuite = (body: { name: string; description?: string }) =>
  api<EvalSuite>('/api/eval-suites', { method: 'POST', body });

export const updateEvalSuite = (
  id: string,
  body: { name?: string; description?: string; judge_profile_name?: string | null },
) => api<EvalSuite>(`/api/eval-suites/${id}`, { method: 'PATCH', body });

export const deleteEvalSuite = (id: string) =>
  api<undefined>(`/api/eval-suites/${id}`, { method: 'DELETE' });

export const listEvalCases = (suiteId: string) =>
  api<{ items: EvalCase[] }>(`/api/eval-suites/${suiteId}/cases`);

export const createEvalCase = (
  suiteId: string,
  body: { name: string; input: Record<string, unknown>; assertions: EvalAssertion[] },
) => api<EvalCase>(`/api/eval-suites/${suiteId}/cases`, { method: 'POST', body });

export const deleteEvalCase = (suiteId: string, caseId: string) =>
  api<undefined>(`/api/eval-suites/${suiteId}/cases/${caseId}`, { method: 'DELETE' });

/** Seed an eval case from a run. With `nodeId`, the judge's reference answer
 *  comes from that step's recorded output instead of the run's final output. */
export const seedCaseFromRun = (suiteId: string, runId: string, options: { nodeId?: string } = {}) =>
  api<EvalCase>(`/api/eval-suites/${suiteId}/cases/from-run/${runId}`, {
    method: 'POST',
    body: options.nodeId ? { node_id: options.nodeId } : {},
  });

/** Fan the suite's cases out as simulate-mode child runs of the flow (202). */
export const triggerEvalRun = (suiteId: string, flowId: string) =>
  api<EvalRun>(`/api/eval-suites/${suiteId}/run`, { method: 'POST', body: { flow_id: flowId } });

export const listEvalRuns = (suiteId: string) =>
  api<{ items: EvalRun[] }>(`/api/eval-suites/${suiteId}/runs`);

export const getEvalRun = (suiteId: string, evalRunId: string) =>
  api<EvalRunDetail>(`/api/eval-suites/${suiteId}/runs/${evalRunId}`);

/** P7.6 online quality: what share of real runs to grade, and how far the
 *  7-day rolling score may drop below the gate score before an alert. */
export interface OnlineEvalConfig {
  sample_pct: number;
  drift_delta: number;
}

export const getOnlineConfig = () => api<OnlineEvalConfig>('/api/eval-suites/online-config');

export const putOnlineConfig = (body: OnlineEvalConfig) =>
  api<OnlineEvalConfig>('/api/eval-suites/online-config', { method: 'PUT', body });

// -- Step Workbench: a flow's own tests (2.4-2.6) --------------------------------

export interface CaseLastResult {
  eval_run_id: string;
  passed: boolean;
  detail: string | null;
  first_failure: string | null;
}

export interface FlowCase extends EvalCase {
  last: CaseLastResult | null;
}

export interface FlowSuite {
  suite: EvalSuite & { flow_id?: string | null };
  cases: FlowCase[];
  run_only: boolean;
  threshold: number | null;
}

export interface FlowSuites {
  own: FlowSuite | null;
  gates: FlowSuite[];
}

export const getFlowSuites = (flowId: string) =>
  api<FlowSuites>(`/api/flows/${flowId}/eval-suites`);

/** Save a case to the flow's own suite (created on the first save). */
export const createFlowCase = (
  flowId: string,
  body: {
    name: string;
    fixture: FlowFixture;
    assertions?: EvalAssertion[];
    source?: 'manual' | 'attempt' | 'synthetic';
  },
) => api<EvalCase>(`/api/flows/${flowId}/test-cases`, { method: 'POST', body });

export const updateEvalCase = (
  suiteId: string,
  caseId: string,
  body: Partial<Pick<EvalCase, 'name' | 'input' | 'assertions' | 'weight'>> & {
    fixture?: FlowFixture;
  },
) => api<EvalCase>(`/api/eval-suites/${suiteId}/cases/${caseId}`, { method: 'PATCH', body });

export interface SeededCase extends EvalCase {
  suggested_checks: EvalAssertion[];
}

export const seedFlowCaseFromRun = (
  suiteId: string,
  runId: string,
  body: {
    scope: FlowFixture['scope'];
    mock?: 'side_effecting' | 'none' | string[];
    suggest_checks?: boolean;
    case_id?: string;
    name?: string;
    assertions?: EvalAssertion[];
  },
) =>
  api<SeededCase>(`/api/eval-suites/${suiteId}/cases/from-run/${runId}`, {
    method: 'POST',
    body,
  });

export const seedCaseFromAttempt = (
  suiteId: string,
  body: {
    node_id: string;
    name?: string;
    inputs?: Record<string, Array<Record<string, unknown>>>;
    variables?: Record<string, unknown>;
    output?: Record<string, Array<Record<string, unknown>>>;
    sent?: Record<string, unknown> | null;
    status?: string;
    assertions?: EvalAssertion[];
    suggest_checks?: boolean;
    case_id?: string;
  },
) =>
  api<SeededCase>(`/api/eval-suites/${suiteId}/cases/from-attempt`, { method: 'POST', body });

/** 2.4: run a suite against the flow's draft, optionally on some cases. */
export const triggerDraftEvalRun = (
  suiteId: string,
  flowId: string,
  caseIds?: string[],
  /** The editor's definition now, so an edit not yet autosaved is what runs. */
  definition?: unknown,
) =>
  api<EvalRun>(`/api/eval-suites/${suiteId}/run`, {
    method: 'POST',
    body: {
      flow_id: flowId,
      draft: true,
      ...(caseIds ? { case_ids: caseIds } : {}),
      ...(definition ? { definition } : {}),
    },
  });

/** 5.2: Save as test case from an attempt, into the flow's own suite. */
export const saveFlowCaseFromAttempt = (
  flowId: string,
  body: Parameters<typeof seedCaseFromAttempt>[1],
) =>
  api<SeededCase>(`/api/flows/${flowId}/test-cases/from-attempt`, { method: 'POST', body });

/** 5.2: Save as test case from a run, into the flow's own suite. */
export const saveFlowCaseFromRun = (
  flowId: string,
  runId: string,
  body: Parameters<typeof seedFlowCaseFromRun>[2],
) =>
  api<SeededCase>(`/api/flows/${flowId}/test-cases/from-run/${runId}`, { method: 'POST', body });

/** 6.2 (D12): move draft pins into the flow's Default case (created or merged). */
export const pinsToDefaultCase = (
  flowId: string,
  body: {
    pins: Record<string, Array<Record<string, unknown>>>;
    triggers?: string[];
    ports?: Record<string, string>;
  },
) => api<EvalCase>(`/api/flows/${flowId}/test-cases/default-from-pins`, { method: 'POST', body });

export const DEFAULT_CASE_NAME = 'Default';

/** The query key every flow-tests surface shares. */
export const flowSuitesKey = (flowId: string) => ['flow-suites', flowId] as const;
