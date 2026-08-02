/**
 * Models API mirrors (P4.1): `/api/models` profile CRUD, the test-connection
 * probe, and the global price book. Field names match the server's Pydantic
 * models — the JSON is the contract. API keys only ever travel inward; the
 * server answers with `has_credential`.
 */

import { api } from './api';

export interface ModelProfile {
  id: string;
  name: string;
  provider: string;
  model: string;
  params: Record<string, unknown>;
  is_default: boolean;
  has_credential: boolean;
  created_at: string;
  updated_at: string;
}

export interface ModelProfileCreate {
  name: string;
  provider: string;
  model: string;
  params?: Record<string, unknown>;
  api_key?: string;
  /** Per-workspace Bedrock SigV4 keys (mutually exclusive with `api_key`). */
  aws_credential?: Record<string, string>;
  is_default?: boolean;
}

/**
 * Each credential is tri-state: omitted = keep the stored credential, an empty
 * value ('' for `api_key`, `{}` for `aws_credential`) = remove it, else
 * replace. At most one of `api_key` / `aws_credential` per request.
 */
export interface ModelProfileUpdate {
  name?: string;
  provider?: string;
  model?: string;
  params?: Record<string, unknown>;
  api_key?: string;
  aws_credential?: Record<string, string>;
  is_default?: boolean;
}

export interface TestConnectionResult {
  ok: boolean;
  message: string;
  latency_ms: number;
}

export interface ModelPricing {
  id: string;
  provider: string;
  model: string;
  input_per_1k: string;
  output_per_1k: string;
  updated_at: string;
}

export const listModelProfiles = () => api<{ items: ModelProfile[] }>('/api/models');

export const createModelProfile = (body: ModelProfileCreate) =>
  api<ModelProfile>('/api/models', { method: 'POST', body });

export const updateModelProfile = (id: string, body: ModelProfileUpdate) =>
  api<ModelProfile>(`/api/models/${id}`, { method: 'PUT', body });

export const deleteModelProfile = (id: string) =>
  api<void>(`/api/models/${id}`, { method: 'DELETE' });

export const testModelProfile = (id: string) =>
  api<TestConnectionResult>(`/api/models/${id}/test`, { method: 'POST' });

export const listModelPricing = () => api<{ items: ModelPricing[] }>('/api/models/pricing');
