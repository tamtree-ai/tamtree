/**
 * Models API mirrors (P4.1): `/api/models` profile CRUD, the test-connection
 * probe, and the global price book. Field names match the server's Pydantic
 * models — the JSON is the contract. API keys only ever travel inward; the
 * server answers with `has_credential`.
 */

import { api } from './api';

/**
 * What a model profile is *for* (P5.1). Not a capability claim — LiteLLM decides
 * what a model can actually do at call time — but what the pickers filter on and
 * what shape "Test connection" uses. Every profile made before P5.1 is `chat`.
 */
export const MODALITIES = ['chat', 'embedding', 'rerank'] as const;
export type Modality = (typeof MODALITIES)[number];

export const MODALITY_LABEL: Record<Modality, string> = {
  chat: 'Chat',
  embedding: 'Embeddings',
  rerank: 'Re-ranking',
};

/** Plain-language, in the question the form actually asks. */
export const MODALITY_HINT: Record<Modality, string> = {
  chat: 'Writes and reasons — agents, workflows, judges.',
  embedding: 'Turns text into vectors so knowledge bases can be searched.',
  rerank: 'Reorders search results by how well they answer the question.',
};

export const modalityLabel = (modality: string): string =>
  MODALITY_LABEL[modality as Modality] ?? modality;

export interface ModelProfile {
  id: string;
  name: string;
  provider: string;
  model: string;
  params: Record<string, unknown>;
  is_default: boolean;
  has_credential: boolean;
  modality: string;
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
  modality?: string;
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
  modality?: string;
}

export interface TestConnectionResult {
  ok: boolean;
  message: string;
  latency_ms: number;
  /** Vector width, from an embedding probe only. `null` everywhere else — the
   *  question has no answer for a chat model, which is not the same as 0. */
  dim: number | null;
}

export interface ModelPricing {
  id: string;
  provider: string;
  model: string;
  input_per_1k: string;
  output_per_1k: string;
  updated_at: string;
}

/** Provider id → plain-language label, shared by the Models page table and
 * anywhere else a profile's provider needs to read as prose (e.g. the Trust
 * page's judge-model indicator) rather than the raw stored value. */
export const PROVIDERS = [
  { value: 'anthropic', label: 'Anthropic' },
  { value: 'openai', label: 'OpenAI' },
  { value: 'bedrock', label: 'Bedrock (AWS)' },
  { value: 'ollama', label: 'Ollama (local)' },
  { value: 'fake', label: 'FakeModel (dev)' },
] as const;

export const providerLabel = (provider: string): string =>
  PROVIDERS.find((entry) => entry.value === provider)?.label ?? provider;

export const listModelProfiles = () => api<{ items: ModelProfile[] }>('/api/models');

/**
 * Only the profiles of one modality (P5.1) — filtered server-side, because a
 * picker that must not show chat models should not be shipped them.
 *
 * A separate function rather than an optional argument on `listModelProfiles`:
 * that one is passed directly as a TanStack `queryFn` in ten places, and a
 * `queryFn` is called with the query context, so an optional first parameter
 * would silently receive an object instead of a modality. `tsc` catches it;
 * having nothing to catch is better.
 */
export const listModelProfilesByModality = (modality: Modality) =>
  api<{ items: ModelProfile[] }>(`/api/models?modality=${modality}`);

export const createModelProfile = (body: ModelProfileCreate) =>
  api<ModelProfile>('/api/models', { method: 'POST', body });

export const updateModelProfile = (id: string, body: ModelProfileUpdate) =>
  api<ModelProfile>(`/api/models/${id}`, { method: 'PUT', body });

export const deleteModelProfile = (id: string) =>
  api<void>(`/api/models/${id}`, { method: 'DELETE' });

export const testModelProfile = (id: string) =>
  api<TestConnectionResult>(`/api/models/${id}/test`, { method: 'POST' });

export const listModelPricing = () => api<{ items: ModelPricing[] }>('/api/models/pricing');
