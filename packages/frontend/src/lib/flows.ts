/**
 * Studio flow/run API mirrors (P2.6): `/api/flows` draft persistence, the
 * draft test-run, and run progress reads. Field names match the server's
 * Pydantic models — the JSON is the contract.
 */

import type { FlowDefinition } from '../editor/types';
import { api } from './api';

export interface StudioFlow {
  id: string;
  name: string;
  flow_type: 'pipeline' | 'crew';
  definition: FlowDefinition | null;
  published_version: number;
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

export interface NodeOutput {
  node_id: string;
  output_ref: string | null;
  ports: Record<string, Array<{ json: Record<string, unknown> }>>;
}

export const listFlows = () => api<{ items: StudioFlow[] }>('/api/flows');

export const getFlow = (id: string) => api<StudioFlow>(`/api/flows/${id}`);

export const createFlow = (name: string, definition: FlowDefinition) =>
  api<StudioFlow>('/api/flows', { method: 'POST', body: { name, definition } });

export const updateFlow = (id: string, body: { name?: string; definition?: FlowDefinition }) =>
  api<StudioFlow>(`/api/flows/${id}`, { method: 'PUT', body });

export const startTestRun = (flowId: string) =>
  api<RunOut>(`/api/flows/${flowId}/test-run`, { method: 'POST' });

export const getNodeOutput = (runId: string, nodeId: string) =>
  api<NodeOutput>(`/api/runs/${runId}/nodes/${nodeId}/output`);

/** The SSE endpoint the editor tails during a test run. */
export const runStreamUrl = (runId: string) => `/api/runs/${runId}/stream`;
