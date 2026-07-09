/**
 * Routing-rules API mirrors (P6.6): `/api/routing-rules` — the per-tier ordered
 * list of model profiles an agent/node routes through (a cascade). Tiers are a
 * fixed enum; at most one rule per tier, so the write is an upsert keyed by
 * tier. Field names match the server's Pydantic models — the JSON is the
 * contract.
 */

import { api } from './api';

/** The fixed routing tiers (`agent_versions.model_tier` + `routing_rules.tier`). */
export const MODEL_TIERS = ['fast', 'balanced', 'deep'] as const;
export type ModelTier = (typeof MODEL_TIERS)[number];

export const MODEL_TIER_LABEL: Record<ModelTier, string> = {
  fast: 'Fast',
  balanced: 'Balanced',
  deep: 'Deep',
};

export const MODEL_TIER_HINT: Record<ModelTier, string> = {
  fast: 'Cheapest, quickest models — for simple, high-volume work.',
  balanced: 'A middle ground of cost and capability for everyday tasks.',
  deep: 'The most capable models — for hard reasoning, at higher cost.',
};

export interface RoutingRule {
  tier: ModelTier;
  profile_names: string[];
  updated_at: string;
}

export const listRoutingRules = () => api<{ items: RoutingRule[] }>('/api/routing-rules');

export const upsertRoutingRule = (tier: ModelTier, profile_names: string[]) =>
  api<RoutingRule>(`/api/routing-rules/${tier}`, { method: 'PUT', body: { profile_names } });

export const deleteRoutingRule = (tier: ModelTier) =>
  api<void>(`/api/routing-rules/${tier}`, { method: 'DELETE' });
