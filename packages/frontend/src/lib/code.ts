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
}

export const runCode = (flowId: string, nodeId: string, body: CodeTestRequest) =>
  api<CodeTestResult>(`/api/flows/${flowId}/nodes/${nodeId}/test-code`, {
    method: 'POST',
    body,
  });
