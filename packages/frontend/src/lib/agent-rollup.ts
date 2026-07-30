/**
 * Client mirror of `GET /api/agents/rollup` (task 6.5/6.6): one batched
 * query set for the whole agents listing. Field names match the server's
 * JSON, which is the contract (`lib/agents.ts`'s style).
 */

import { api } from './api';

export interface AgentRollupEntry {
  agent_id: string;
  /** D-AI26: active-graph scan, runs-independent. */
  referenced_by_flows: number;
  runs: number;
  /** `window_days` buckets, UTC, oldest -> newest, zero-filled. */
  runs_by_day: number[];
  last_run_at: string | null;
  /** `Decimal` on the server, so a JSON string — never coerce and re-round. */
  spend_usd: string;
}

export interface AgentRollupTotals {
  agents_total: number;
  added_this_month: number;
  runs: number;
  runs_prev: number;
  avg_run_ms: number | null;
  spend_usd: string;
  spend_prev: string;
  distinct_flows: number;
}

export interface AgentRollup {
  window_days: number;
  totals: AgentRollupTotals;
  agents: AgentRollupEntry[];
}

export const getAgentsRollup = (days = 7) => api<AgentRollup>(`/api/agents/rollup?days=${days}`);
