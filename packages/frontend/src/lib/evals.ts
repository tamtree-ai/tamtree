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
