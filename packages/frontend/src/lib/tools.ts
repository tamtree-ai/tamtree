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
  last_sync_at: string | null;
  last_error: string | null;
  tool_count: number;
  created_at: string;
  updated_at: string;
}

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
  spec: ToolSpec;
}

export interface McpServerCreate {
  name: string;
  url: string;
}

export interface SyncResult {
  created: number;
  updated: number;
  pending_review: number;
  total: number;
}

export const listTools = () => api<{ items: Tool[] }>('/api/tools');

export const listMcpServers = () => api<{ items: McpServer[] }>('/api/mcp-servers');

export const createMcpServer = (body: McpServerCreate) =>
  api<McpServer>('/api/mcp-servers', { method: 'POST', body });

export const syncMcpServer = (id: string) =>
  api<SyncResult>(`/api/mcp-servers/${id}/sync`, { method: 'POST' });

export const approveMcpServer = (id: string) =>
  api<SyncResult>(`/api/mcp-servers/${id}/approve`, { method: 'POST' });

export const deleteMcpServer = (id: string) =>
  api<void>(`/api/mcp-servers/${id}`, { method: 'DELETE' });
