/**
 * Policies API mirrors (P4.7): `/api/policies` CRUD. Versioned governance
 * documents compiled into prompt-assembly slot ①. Field names match the
 * server's Pydantic models — the JSON is the contract.
 */

import { api } from './api';

export type PolicyEnforcement = 'advisory' | 'mandatory';

export interface Policy {
  id: string;
  name: string;
  content_md: string;
  enforcement: PolicyEnforcement;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface PolicyCreate {
  name: string;
  content_md: string;
  enforcement?: PolicyEnforcement;
}

export interface PolicyUpdate {
  name?: string;
  content_md?: string;
  enforcement?: PolicyEnforcement;
}

export const listPolicies = () => api<{ items: Policy[] }>('/api/policies');

export const createPolicy = (body: PolicyCreate) =>
  api<Policy>('/api/policies', { method: 'POST', body });

export const updatePolicy = (id: string, body: PolicyUpdate) =>
  api<Policy>(`/api/policies/${id}`, { method: 'PATCH', body });

export const deletePolicy = (id: string) =>
  api<void>(`/api/policies/${id}`, { method: 'DELETE' });
