/**
 * Feedback client (P7.6): what real users thought of runs. Negative ratings
 * (≤ 2) were auto-seeded as eval cases server-side — `seeded_case_id` marks
 * the loop already closed for that row.
 */

import { api } from './api';

export interface FeedbackItem {
  id: string;
  run_id: string;
  flow_id: string;
  rating: number;
  comment: string;
  seeded_case_id: string | null;
  created_at: string;
}

export const listFeedback = (filters: { flow_id?: string; limit?: number } = {}) => {
  const query = new URLSearchParams(
    Object.entries(filters)
      .filter(([, value]) => value != null)
      .map(([key, value]) => [key, String(value)]),
  ).toString();
  return api<{ items: FeedbackItem[] }>(`/api/feedback${query ? `?${query}` : ''}`);
};
