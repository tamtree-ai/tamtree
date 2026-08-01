/**
 * Tools & MCP API (P5.5): `/api/tools`, `/api/mcp-servers`.
 */

import { api } from './api';
import type { ToolSpec } from './tools-types';

export interface McpServer {
  id: string;
  name: string;
  url: string;
  status: string;
  description: string;
  last_sync_at: string | null;
  last_error: string | null;
  tool_count: number;
  auth_type: string;
  credential_id: string | null;
  // Present only right after registering an OAuth2 server: redirect here to sign in.
  authorize_url?: string | null;
  created_at: string;
  updated_at: string;
}

export type McpAuthType = 'none' | 'api_key' | 'bearer' | 'oauth2';

export interface Tool {
  id: string;
  name: string;
  description: string;
  kind: string;
  side_effecting: boolean;
  review_status: string;
  mcp_server_id: string | null;
  mcp_server_name: string | null;
  endpoint: string | null;
  entrypoint: string | null;
  flow_id: string | null;
  input_schema: Record<string, unknown>;
  egress_allowlist: string[];
  spec: ToolSpec;
}

export interface ToolTestResult {
  ok: boolean;
  output: Record<string, unknown> | null;
  error: string | null;
  duration_ms: number;
  deduplicated: boolean;
}

export interface McpServerCreate {
  name: string;
  url: string;
  auth_type?: McpAuthType;
  // Secret fields for the chosen auth type (never returned by the API).
  auth?: Record<string, string>;
}

export interface SyncResult {
  created: number;
  updated: number;
  pending_review: number;
  total: number;
}

export type ToolStatusFilter = 'all' | 'approved' | 'pending_review' | 'suspended';

/** The D-AI3 picker filters. All optional — omit them all for the old behaviour. */
export interface ToolQuery {
  /** Case-insensitive substring over name + description. */
  q?: string;
  /** Scope to one MCP server (the picker's lazy group expansion). */
  mcpServerId?: string;
  /** Bulk-hydrate a known set of tools in one call. */
  ids?: string[];
  /** 1..200. Omit for an unwindowed list. */
  limit?: number;
  offset?: number;
}

/** Matches before `limit`/`offset` — drives "showing the first 50 of N". */
export interface ToolPage {
  items: Tool[];
  total: number;
}

export const listTools = (status?: ToolStatusFilter, query: ToolQuery = {}) => {
  const params = new URLSearchParams();
  if (status) params.set('status', status);
  if (query.q) params.set('q', query.q);
  if (query.mcpServerId) params.set('mcp_server_id', query.mcpServerId);
  for (const id of query.ids ?? []) params.append('ids', id);
  if (query.limit !== undefined) params.set('limit', String(query.limit));
  if (query.offset) params.set('offset', String(query.offset));
  const search = params.toString();
  return api<ToolPage>(search ? `/api/tools?${search}` : '/api/tools');
};

export const testTool = (id: string, input: Record<string, unknown>, confirmSideEffects = false) =>
  api<ToolTestResult>(`/api/tools/${id}/test`, {
    method: 'POST',
    body: { input, confirm_side_effects: confirmSideEffects },
  });

export const setToolRisk = (id: string, sideEffecting: boolean) =>
  api<Tool>(`/api/tools/${id}`, { method: 'PATCH', body: { side_effecting: sideEffecting } });

export interface McpServerUsageAgent {
  agent_id: string;
  name: string;
}

export const listMcpServers = () => api<{ items: McpServer[] }>('/api/mcp-servers');

export const getMcpServer = (id: string) => api<McpServer>(`/api/mcp-servers/${id}`);

export const updateMcpServerDescription = (id: string, description: string) =>
  api<McpServer>(`/api/mcp-servers/${id}`, { method: 'PATCH', body: { description } });

export const getMcpServerUsage = (id: string) =>
  api<{ items: McpServerUsageAgent[] }>(`/api/mcp-servers/${id}/usage`);

export const createMcpServer = (body: McpServerCreate) =>
  api<McpServer>('/api/mcp-servers', { method: 'POST', body });

export const syncMcpServer = (id: string) =>
  api<SyncResult>(`/api/mcp-servers/${id}/sync`, { method: 'POST' });

export const approveMcpServer = (id: string) =>
  api<SyncResult>(`/api/mcp-servers/${id}/approve`, { method: 'POST' });

export const deleteMcpServer = (id: string) =>
  api<void>(`/api/mcp-servers/${id}`, { method: 'DELETE' });
