/**
 * Studio conversation API mirrors (P4.6): durable crew test threads over
 * `/api/conversations` (session auth, same contract as §6.9 `/v1`).
 */

import { api } from './api';

export type HumanDecision = 'approve' | 'edit' | 'reject' | 'respond';

export interface Conversation {
  id: string;
  flow_id: string;
  current_workflow_id: string | null;
  created_at: string;
}

export interface MessageAccepted {
  run_id: string;
}

export const createConversation = (flowId: string, simulateUntrusted = false) =>
  api<Conversation>('/api/conversations', {
    method: 'POST',
    body: { flow_id: flowId, simulate_untrusted: simulateUntrusted },
  });

export const postConversationMessage = (
  conversationId: string,
  body: { content?: string; decision?: HumanDecision; edited_args?: Record<string, unknown> },
) =>
  api<MessageAccepted>(`/api/conversations/${conversationId}/message`, {
    method: 'POST',
    body,
  });
