/**
 * Workflow-composer API mirrors (§20.3, P3.1): post a turn, then tail it.
 *
 * A composer turn is deliberately not a run (D-CO5) — it writes no `runs` row
 * and appears in no history — so it gets its own routes and its own stream
 * rather than riding `/api/runs`. The stream is otherwise an ordinary §17.4
 * SSE stream, which is why `useRunStream` can follow it with nothing more than
 * a URL override.
 *
 * Field names match the server's `ComposerMessageIn` — the JSON is the
 * contract (`packages/server/tamtree_server/composer_api.py`).
 */

import type { FlowDefinition } from '../editor/types';
import { api } from './api';

/** One prior turn of the panel's local transcript (D-CO4: not persisted). */
export interface ComposerChatTurn {
  role: 'user' | 'assistant';
  content: string;
}

export interface ComposerMessageBody {
  content: string;
  /** The canvas draft as it stands — sent unvalidated on purpose; a draft
   *  mid-edit legitimately carries advisory gaps the worker tolerates. */
  definition: FlowDefinition;
  messages: ComposerChatTurn[];
  /** B3's context chips — the steps this turn is about, `[]` meaning the whole
   *  flow. Supersedes `selected_node_id`, which the server still accepts as the
   *  one-node shorthand for clients that predate the chips. */
  context_node_ids?: string[];
  selected_node_id?: string | null;
  /** Omitted / null → the workspace default profile. */
  model_profile_id?: string | null;
}

export interface ComposerTurnAccepted {
  turn_id: string;
}

/** Wire mirror of `FlowEditEvent` — advisory chip UI, ordered by `revision`. */
export interface FlowEditPayload {
  event: 'flow_edit';
  op:
    | 'add_node'
    | 'update_node'
    | 'remove_node'
    | 'add_connection'
    | 'remove_connection'
    | 'set_flow_settings';
  node_id: string | null;
  summary: string;
  detail: Record<string, unknown>;
  revision: number;
}

/** Wire mirror of `ComposerDoneEvent` — `definition` is the authoritative
 *  result of the turn and is applied as one undo step. */
export interface ComposerDonePayload {
  event: 'composer_done';
  status: 'applied' | 'no_changes' | 'failed';
  definition: FlowDefinition | null;
  open_items: string[];
  revision: number;
}

/** 202 + a turn id; the panel then follows `composerStreamUrl`. Throws the
 *  usual `ApiError` — the panel handles 409 `no_model_profiles`, 402
 *  `budget_exceeded`, 413 `payload_too_large` and 503 by code. */
export const postComposerMessage = (flowId: string, body: ComposerMessageBody) =>
  api<ComposerTurnAccepted>(`/api/flows/${flowId}/composer/message`, {
    method: 'POST',
    body,
  });

export const composerStreamUrl = (flowId: string, turnId: string, after?: string) => {
  const base = `/api/flows/${flowId}/composer/turns/${turnId}/stream`;
  return after ? `${base}?after=${encodeURIComponent(after)}` : base;
};

/** Plain-language copy for the codes the composer panel can actually hit.
 *  Anything else falls through to the server's own message. */
export function composerErrorMessage(cause: unknown): string {
  const code = (cause as { code?: string } | null)?.code;
  switch (code) {
    case 'no_model_profiles':
      return 'Add a model profile to use the Composer.';
    case 'budget_exceeded':
      return 'Monthly budget reached — the Composer runs on your own models.';
    case 'payload_too_large':
      return 'This flow is too large for the Composer to work on.';
    case 'unavailable':
      return 'The Composer is unavailable right now. Try again in a moment.';
    default:
      return cause instanceof Error ? cause.message : 'Something went wrong.';
  }
}
