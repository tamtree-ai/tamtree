/**
 * Crew editor test chat (P4.6): conversation-backed crew runs over §17.4 SSE.
 * Input is enabled only on `awaiting_human`; approval gates post
 * `decision` / `edited_args` to `POST /api/conversations/{cid}/message`.
 */

import { useCallback, useEffect, useRef, useState } from 'react';

import { Button } from '../components/ui/button';
import { useRunStream } from '../hooks/useRunStream';
import {
  createConversation,
  postConversationMessage,
  type HumanDecision,
} from '../lib/conversations';
import {
  ApprovalCard,
  AwaitingBanner,
  ChatInputBar,
  ChatMessageList,
  UsageFooter,
} from './chat/ChatBubbles';
import { applyRunEvent, idleChatProgress, newRunProgress, type ChatItem, type RunProgress } from './run';

export interface CrewChatPanelProps {
  flowId: string;
}

function optimisticUserMessage(content: string): ChatItem {
  return { id: `optimistic-${Date.now()}`, type: 'user', content };
}

export function CrewChatPanel({ flowId }: CrewChatPanelProps) {
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [progress, setProgress] = useState<RunProgress | null>(null);
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bootstrapped = useRef(false);
  const scrollRef = useRef<HTMLDivElement>(null);
  const activeRunIdRef = useRef<string | null>(null);
  activeRunIdRef.current = activeRunId;

  const ensureConversation = useCallback(async () => {
    if (conversationId) return conversationId;
    const conversation = await createConversation(flowId);
    setConversationId(conversation.id);
    return conversation.id;
  }, [conversationId, flowId]);

  useEffect(() => {
    if (bootstrapped.current) return;
    bootstrapped.current = true;
    void ensureConversation().catch((cause: unknown) => {
      setError(cause instanceof Error ? cause.message : 'Could not start a test conversation.');
    });
  }, [ensureConversation]);

  useRunStream(activeRunId, {
    onEvent: (data) => {
      setProgress((current) => {
        if (!current || current.runId !== activeRunIdRef.current) return current;
        return applyRunEvent(current, data);
      });
    },
    onTerminal: () => setActiveRunId(null),
  });

  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    if (typeof el.scrollTo === 'function') {
      el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' });
    } else {
      el.scrollTop = el.scrollHeight;
    }
  }, [progress?.messages.length, progress?.awaitingHuman]);

  const postMessage = useCallback(
    async (body: {
      content?: string;
      decision?: HumanDecision;
      edited_args?: Record<string, unknown>;
    }) => {
      setPending(true);
      setError(null);
      try {
        const cid = await ensureConversation();
        if (body.content?.trim()) {
          const userItem = optimisticUserMessage(body.content.trim());
          setProgress((current) => {
            if (current) {
              return { ...current, messages: [...current.messages, userItem] };
            }
            return {
              ...idleChatProgress(),
              chatStatus: 'running',
              messages: [userItem],
            };
          });
        }
        const accepted = await postConversationMessage(cid, body);
        setActiveRunId(accepted.run_id);
        setProgress((current) => {
          const base = newRunProgress(accepted.run_id);
          if (!current) return base;
          if (current.runId === accepted.run_id) return current;
          return { ...base, messages: current.messages, usage: current.usage };
        });
      } catch (cause: unknown) {
        setError(cause instanceof Error ? cause.message : 'Message failed.');
      } finally {
        setPending(false);
      }
    },
    [ensureConversation],
  );

  const restart = useCallback(() => {
    setConversationId(null);
    setProgress(null);
    setActiveRunId(null);
    setError(null);
    bootstrapped.current = false;
  }, []);

  const awaiting = progress?.awaitingHuman ?? null;
  const inputEnabled = progress?.chatStatus === 'awaiting_human';
  const canStart = !progress || progress.messages.length === 0;

  return (
    <aside className="flex min-h-0 flex-col border-l border-hairline bg-surface">
      <div className="flex items-center gap-2 border-b border-hairline px-3.5 py-2.5">
        <h2 className="text-[13.5px] font-semibold text-ink">Test your crew</h2>
        <span className="ml-auto" />
        <Button variant="ghost" size="sm" title="Restart conversation" onClick={restart}>
          ↺
        </Button>
      </div>
      <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto px-3.5 py-3">
        {progress?.messages.length ? (
          <ChatMessageList items={progress.messages} />
        ) : (
          <div className="space-y-3">
            <p className="text-[13px] text-ink-3">
              Send a message to exercise the draft crew. Traces and replies stream here live.
            </p>
            <Button
              size="sm"
              disabled={pending || !canStart}
              onClick={() => void postMessage({ content: 'Hello' })}
            >
              Send a test message
            </Button>
          </div>
        )}
        {awaiting && <div className="mt-2.5">{<AwaitingBanner state={awaiting} />}</div>}
        {awaiting?.kind === 'approval' && awaiting.pendingTool && (
          <div className="mt-2.5">
            <ApprovalCard
              pendingTool={awaiting.pendingTool}
              disabled={pending}
              onApprove={() => void postMessage({ decision: 'approve' })}
              onReject={(message) =>
                void postMessage({ decision: 'reject', content: message || 'Rejected.' })
              }
              onEdit={(edited_args) => void postMessage({ decision: 'edit', edited_args })}
            />
          </div>
        )}
        {error && <p className="mt-2 text-[12.5px] text-critical-ink">{error}</p>}
      </div>
      <div className="border-t border-hairline px-3.5 py-3">
        <ChatInputBar
          enabled={inputEnabled}
          pending={pending}
          placeholder={
            inputEnabled
              ? 'Reply as the customer, or answer the agent…'
              : 'Waiting for the agent…'
          }
          onSend={(content) => void postMessage({ content })}
        />
        <UsageFooter usage={progress?.usage ?? null} />
      </div>
    </aside>
  );
}
