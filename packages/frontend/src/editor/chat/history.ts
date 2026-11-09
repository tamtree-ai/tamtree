/**
 * The crew test chat's history picker: a chat the person left (↻ restarts the
 * panel, it never deletes) reopened in the panel, so they can read it and go on
 * talking. The transcript is the one `/conversations/:id` reads
 * (`GET /api/conversations/{id}`), mapped onto the panel's own chat items.
 *
 * A latest turn that is still going is left out of the transcript: the panel
 * follows that run over its stream instead, which replays the turn's events
 * (its question included, so the "Waiting for you" banner comes back).
 */

import type {
  StudioConversation,
  StudioConversationGroup,
  StudioRunGroupItem,
  TranscriptEntry,
} from '../../lib/flows';
import { continueRunProgress, idleChatProgress, type ChatItem, type RunProgress } from '../run';

/** Turn states the stream still has something to say about. */
const LIVE = new Set(['queued', 'running', 'awaiting_human']);

const DECISION_TEXT: Record<string, string> = {
  approve: 'Approved',
  reject: 'Rejected',
  edit: 'Approved with edits',
  respond: 'Replied',
};

/** The editor's own test chats, newest first. A chat run on the draft is a
 *  manual test (`flow_version` 0); a widget visitor's runs on a published
 *  version, and is theirs to continue, not the author's. */
export function editorChats(items: readonly StudioRunGroupItem[]): StudioConversationGroup[] {
  return items.flatMap((item) =>
    item.kind === 'conversation' && item.conversation && item.conversation.latest.flow_version === 0
      ? [item.conversation]
      : [],
  );
}

/** The picker's search: the chat's name, case-insensitive, all words. */
export function matchesChat(chat: StudioConversationGroup, query: string): boolean {
  const name = (chat.title ?? '').toLowerCase();
  return query
    .toLowerCase()
    .split(/\s+/)
    .filter(Boolean)
    .every((word) => name.includes(word));
}

/** A row's tooltip: what the name and the age leave out. */
export function chatSummary(chat: StudioConversationGroup): string {
  const parts = [`${chat.turns} ${chat.turns === 1 ? 'turn' : 'turns'}`];
  if (chat.failed_turns > 0) parts.push(`${chat.failed_turns} failed`);
  if (chat.latest.status === 'running' || chat.latest.status === 'awaiting_human') {
    parts.push('still going');
  }
  return parts.join(' · ');
}

function entryItems(entries: readonly TranscriptEntry[]): ChatItem[] {
  const items: ChatItem[] = [];
  entries.forEach((entry, index) => {
    const seq = items.length + 1;
    const id = `history-${entry.run_id}-${index}`;
    switch (entry.kind) {
      case 'user': {
        const decided = entry.decision ? (DECISION_TEXT[entry.decision] ?? entry.decision) : null;
        const content = decided ? (entry.text ? `${decided}: ${entry.text}` : decided) : entry.text;
        items.push({ id, seq, type: 'user', content });
        return;
      }
      case 'question': {
        // An approval's verdict is its own line; only a question asked for
        // input is kept, with the reply that answered it.
        if (entry.question_kind === 'approval') return;
        const reply = entries
          .slice(index + 1)
          .find((later) => later.run_id === entry.run_id && later.kind === 'user');
        items.push({
          id,
          seq,
          type: 'question',
          prompt: entry.text,
          ...(reply ? { answer: reply.text } : {}),
        });
        return;
      }
      case 'answer':
        items.push({ id, seq, type: 'assistant', content: entry.text });
        return;
      case 'error':
        items.push({ id, seq, type: 'banner', status: 'failed', message: entry.text });
        return;
      case 'notice':
        items.push({ id, seq, type: 'banner', status: 'cancelled', message: entry.text });
    }
  });
  return items;
}

export interface ReopenedChat {
  progress: RunProgress;
  /** The latest turn, when it is still going: the panel follows its stream. */
  liveRunId: string | null;
}

export function reopenConversation(conversation: StudioConversation): ReopenedChat {
  const latest = conversation.turns.at(-1) ?? null;
  const live = latest && LIVE.has(latest.status) ? latest : null;
  const messages = entryItems(
    live ? conversation.transcript.filter((entry) => entry.run_id !== live.id) : conversation.transcript,
  );
  const settled: RunProgress = {
    ...idleChatProgress(),
    runId: latest?.id ?? '',
    messages,
  };
  if (live) return { progress: continueRunProgress(live.id, settled), liveRunId: live.id };
  return {
    progress: {
      ...settled,
      endedAt: Date.now(),
      // The failed status is what offers Retry on the closing banner.
      status:
        latest?.status === 'failed' ? 'failed' : latest?.status === 'cancelled' ? 'cancelled' : 'succeeded',
    },
    liveRunId: null,
  };
}
