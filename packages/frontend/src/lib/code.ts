/** CN3 in-editor Run Code (T1.4/T1.5): execute one Code node against sample
 *  input through the studio `test-code` endpoint — the same runtime a real run
 *  uses. Editor tooling only: it creates no run and fires no side effects. */

import { api } from './api';

export interface CodeInputRow {
  key: string;
  value: unknown;
}

export interface CodeTestRequest {
  code: string;
  language: string;
  input_data: CodeInputRow[];
  /** Omitted → the server falls back to the node's pinned upstream output. */
  sample_items?: Record<string, unknown>[];
  /** The run the editor has open. Its stored step outputs become the `$node()`
   *  scope, so a test resolves against the run on screen rather than against
   *  pinned data the author may not have refreshed. Omitted → pins only, the
   *  behaviour before this existed. */
  run_id?: string;
  /** D-CN8 egress level; `network_hosts` applies only to `allowlist`. */
  network?: 'off' | 'allowlist' | 'full';
  network_hosts?: unknown[];
  timeout_s?: number;
}

export interface CodeTestResult {
  ok: boolean;
  items?: Record<string, unknown>[] | null;
  logs?: string[] | null;
  error?: string | null;
  detail?: string | null;
  duration_ms: number;
  /** §6.7 `$vars` as this test resolved them — the flow's *declared starting
   *  values*, since Run Code has no run to read live state from. Reported on
   *  every outcome, failures included. Absent on a response from a server
   *  predating P1; `{}` when the flow declares no variables, and the pane
   *  reads both as "say nothing". */
  variables?: Record<string, unknown>;
  /** §G2: the Inputs rows as this run resolved them — the `inputs` dict the
   *  sandbox was handed. The card prints each row's value between its `{{ }}`
   *  and the `inputs['name']` the code reads, which is the one thing that
   *  makes the two spellings legible as one wire. Reported on failures too.
   *  Absent on a server predating §G2; `{}` when there are no rows, and the
   *  card reads both as "say nothing" — same contract as `variables`. */
  inputs?: Record<string, unknown>;
}

export const runCode = (flowId: string, nodeId: string, body: CodeTestRequest) =>
  api<CodeTestResult>(`/api/flows/${flowId}/nodes/${nodeId}/test-code`, {
    method: 'POST',
    body,
  });
