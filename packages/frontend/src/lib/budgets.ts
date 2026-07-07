/**
 * Budgets & usage API mirrors (P4.9): `/api/budgets` CRUD and
 * `/api/usage/summary` month-to-date rollup. Field names match the server's
 * Pydantic models — the JSON is the contract.
 */

import { api } from './api';

export interface Budget {
  monthly_limit_usd: string;
  enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface BudgetEnvelope {
  budget: Budget | null;
}

export interface UsageSummary {
  month: string;
  tokens_in: number;
  tokens_out: number;
  cost_usd: string;
  budget: Budget | null;
}

export interface BudgetPut {
  monthly_limit_usd: string;
  enabled?: boolean;
}

export const getBudget = () => api<BudgetEnvelope>('/api/budgets');

export const putBudget = (body: BudgetPut) =>
  api<BudgetEnvelope>('/api/budgets', { method: 'PUT', body });

export const deleteBudget = () => api<void>('/api/budgets', { method: 'DELETE' });

export const getUsageSummary = () => api<UsageSummary>('/api/usage/summary');
