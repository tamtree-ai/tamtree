/**
 * Agents API mirrors (P-AGENTS): `/api/agents` CRUD. A reusable agent
 * definition — instructions, model, persona, policies, and skill/tool/knowledge
 * attachments — that a crew's lead references by id. Field names match the
 * server's Pydantic models; the JSON is the contract.
 */

import { api } from './api';
import type { MemoryMode } from './memories';
import type { ModelTier } from './routing';

/**
 * The resolved attachment summaries (D-AI4) the server sends alongside the id
 * arrays: enough to render the agent's whole capability surface — names,
 * sources, and any status that decayed after attach — from one payload, with no
 * catalog download. Ordered by `attach_order`.
 */
export interface AgentToolSummary {
  id: string;
  name: string;
  description: string;
  side_effecting: boolean;
  review_status: string;
  mcp_server_id: string | null;
  mcp_server_name: string | null;
  kind: string;
}

export interface AgentSkillSummary {
  skill_version_id: string;
  skill_id: string;
  name: string;
  version: number;
  scan_status: string;
}

export interface AgentKnowledgeSummary {
  id: string;
  name: string;
}

export interface Agent {
  id: string;
  name: string;
  /** One plain-language line: what this agent is for. Unversioned identity,
   *  like `name` -- editing it does not publish a version (D-AI11). */
  description: string | null;
  version: number;
  instructions: string;
  model_profile_id: string | null;
  model_profile_name: string | null;
  persona_id: string | null;
  persona_name: string | null;
  policy_ids: string[];
  allow_general_subagents: boolean;
  memory_mode: MemoryMode;
  model_tier: ModelTier | null;
  skill_version_ids: string[];
  tool_ids: string[];
  knowledge_base_ids: string[];
  tools: AgentToolSummary[];
  skills: AgentSkillSummary[];
  knowledge: AgentKnowledgeSummary[];
  created_at: string;
  updated_at: string;
}

export interface AgentCreate {
  name: string;
  description?: string | null;
  instructions?: string;
  model_profile_id?: string | null;
  persona_id?: string | null;
  policy_ids?: string[];
  allow_general_subagents?: boolean;
  memory_mode?: MemoryMode;
  model_tier?: ModelTier | null;
  skill_version_ids?: string[];
  tool_ids?: string[];
  knowledge_base_ids?: string[];
}

export interface AgentUpdate {
  name?: string;
  description?: string | null;
  instructions?: string;
  model_profile_id?: string | null;
  persona_id?: string | null;
  policy_ids?: string[];
  allow_general_subagents?: boolean;
  memory_mode?: MemoryMode;
  model_tier?: ModelTier | null;
  skill_version_ids?: string[];
  tool_ids?: string[];
  knowledge_base_ids?: string[];
}

export const listAgents = () => api<{ items: Agent[] }>('/api/agents');

export const getAgent = (id: string) => api<Agent>(`/api/agents/${id}`);

export const createAgent = (body: AgentCreate) =>
  api<Agent>('/api/agents', { method: 'POST', body });

export const updateAgent = (id: string, body: AgentUpdate) =>
  api<Agent>(`/api/agents/${id}`, { method: 'PATCH', body });

export const deleteAgent = (id: string) => api<void>(`/api/agents/${id}`, { method: 'DELETE' });
