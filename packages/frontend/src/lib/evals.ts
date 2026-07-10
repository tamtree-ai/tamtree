/**
 * Eval suites client (P7.3/P7.7) — the slice the run view needs today:
 * list the suites and seed a case from a run (optionally from one step's
 * output via `node_id`). Suite/case management UI is the Evals page's job.
 */

import { api } from './api';

export interface EvalSuite {
  id: string;
  name: string;
  description: string;
  judge_profile_name: string | null;
  case_count: number;
}

export interface EvalCase {
  id: string;
  suite_id: string;
  name: string;
  input: Record<string, unknown>;
  assertions: unknown[];
  weight: number;
  source: string;
  source_run_id: string | null;
}

export const listEvalSuites = () => api<{ items: EvalSuite[] }>('/api/eval-suites');

/** Seed an eval case from a run. With `nodeId`, the judge's reference answer
 *  comes from that step's recorded output instead of the run's final output. */
export const seedCaseFromRun = (suiteId: string, runId: string, options: { nodeId?: string } = {}) =>
  api<EvalCase>(`/api/eval-suites/${suiteId}/cases/from-run/${runId}`, {
    method: 'POST',
    body: options.nodeId ? { node_id: options.nodeId } : {},
  });
