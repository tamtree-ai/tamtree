/**
 * Studio flow/run API mirrors (P2.6/P2.7): `/api/flows` draft persistence,
 * the draft test-run, run progress reads, and the executions list. Field
 * names match the server's Pydantic models — the JSON is the contract.
 */

import type { FlowDefinition } from '../editor/types';
import { api } from './api';

export interface StudioFlow {
  id: string;
  name: string;
  flow_type: 'pipeline' | 'crew';
  definition: FlowDefinition | null;
  published_version: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface RunOut {
  id: string;
  flow_id: string;
  flow_version: number;
  status: string;
  error: Record<string, unknown> | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface StepOut {
  step_index: number;
  node_id: string | null;
  node_type: string;
  status: string;
  output_ref: string | null;
  duration_ms: number | null;
  error: Record<string, unknown> | null;
}

/** A run as the executions list sees it (server `StudioRunOut`). */
export interface StudioRun extends RunOut {
  flow_name: string;
  trigger_type: string;
  step_count: number;
}

export interface StudioRunPage {
  items: StudioRun[];
  next_cursor: string | null;
}

export interface NodeOutput {
  node_id: string;
  output_ref: string | null;
  ports: Record<string, Array<{ json: Record<string, unknown> }>>;
}

export const listFlows = () => api<{ items: StudioFlow[] }>('/api/flows');

export const getFlow = (id: string) => api<StudioFlow>(`/api/flows/${id}`);

export const createFlow = (
  name: string,
  definition: FlowDefinition,
  flowType: FlowDefinition['flow_type'] = definition.flow_type,
) =>
  api<StudioFlow>('/api/flows', {
    method: 'POST',
    body: { name, flow_type: flowType, definition },
  });

export const updateFlow = (id: string, body: { name?: string; definition?: FlowDefinition }) =>
  api<StudioFlow>(`/api/flows/${id}`, { method: 'PUT', body });

/** P3.1 lifecycle: draft → publish (immutable version) → activate (triggers on). */
export const publishFlow = (id: string) =>
  api<StudioFlow>(`/api/flows/${id}/publish`, { method: 'POST' });

export const activateFlow = (id: string) =>
  api<StudioFlow>(`/api/flows/${id}/activate`, { method: 'POST' });

export const deactivateFlow = (id: string) =>
  api<StudioFlow>(`/api/flows/${id}/deactivate`, { method: 'POST' });

/** Run the draft; with `startNodeId` (P3.4) only that step and its
 *  downstream execute — upstream data comes from pinned outputs. */
export const startTestRun = (flowId: string, startNodeId?: string) =>
  api<StudioRun>(`/api/flows/${flowId}/test-run`, {
    method: 'POST',
    ...(startNodeId ? { body: { start_node_id: startNodeId } } : {}),
  });

export const listRuns = (options: { flowId?: string; cursor?: string; limit?: number } = {}) => {
  const params = new URLSearchParams();
  if (options.flowId) params.set('flow_id', options.flowId);
  if (options.cursor) params.set('cursor', options.cursor);
  if (options.limit) params.set('limit', String(options.limit));
  const query = params.toString();
  return api<StudioRunPage>(`/api/runs${query ? `?${query}` : ''}`);
};

export const getRun = (id: string) => api<StudioRun>(`/api/runs/${id}`);

export const getRunSteps = (id: string) => api<{ items: StepOut[] }>(`/api/runs/${id}/steps`);

export const getNodeOutput = (runId: string, nodeId: string) =>
  api<NodeOutput>(`/api/runs/${runId}/nodes/${nodeId}/output`);

/** The SSE endpoint the editor tails during a test run. */
export const runStreamUrl = (runId: string, after?: string) => {
  const base = `/api/runs/${runId}/stream`;
  return after ? `${base}?after=${encodeURIComponent(after)}` : base;
};
