/**
 * Crew editor test chat (P4.6): conversation-backed crew runs over §17.4 SSE.
 * Input is enabled only on `awaiting_human`; approval gates post
 * `decision` / `edited_args` to `POST /api/conversations/{cid}/message`.
 */

import { useCallback, useEffect, useRef, useState } from 'react';

import { RotateCcw } from 'lucide-react';

import { Button, Switch } from '../components/ui';
import { useRunStream } from '../hooks/useRunStream';
import { runTriggerErrorMessage } from '../lib/api';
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
import {
  applyRunEvent,
  idleChatProgress,
  newRunProgress,
  nextChatSeq,
  type ChatItem,
  type RunProgress,
} from './run';

export interface CrewChatPanelProps {
  flowId: string;
  /** Bumped by the header's "Try your crew" control to focus the input (Task 1.1). */
  focusSignal?: number;
  /** CF3.2 — a crew member the author just pressed **Test this member** on.
   *  It names that member in the placeholder and **does nothing else**: a crew
   *  runs as one conversation, so the message still goes to the crew. There is
   *  no per-member run route on the server (deferred #3), and a placeholder is
   *  the honest size of what this can promise — the panel's own title attribute
   *  in `MemberInspector` says so in words. */
  testMember?: string | null;
  /** R2-F-004: 0 or undefined means never published — the badge read this
   *  rather than hardcoding "Draft" regardless of publish state. */
  publishedVersion?: number;
}

function optimisticUserMessage(content: string, seq: number): ChatItem {
  return { id: `optimistic-${Date.now()}`, seq, type: 'user', content };
}

export function CrewChatPanel({
  flowId,
  focusSignal,
  testMember,
  publishedVersion,
}: CrewChatPanelProps) {
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [progress, setProgress] = useState<RunProgress | null>(null);
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [asCustomer, setAsCustomer] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);
  const activeRunIdRef = useRef<string | null>(null);
  activeRunIdRef.current = activeRunId;
  const asCustomerRef = useRef(false);
  asCustomerRef.current = asCustomer;

  // Created lazily on the first message so the channel toggle below is honoured
  // (a thread's trusted/untrusted channel is fixed at creation).
  const ensureConversation = useCallback(async () => {
    if (conversationId) return conversationId;
    // §6.8 preview: an untrusted-channel thread routes side-effecting tools
    // through the approval gate, so the builder sees the customer's experience.
    const conversation = await createConversation(flowId, asCustomerRef.current);
    setConversationId(conversation.id);
    return conversation.id;
  }, [conversationId, flowId]);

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
          const content = body.content.trim();
          setProgress((current) => {
            const userItem = optimisticUserMessage(content, nextChatSeq(current?.messages ?? []));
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
        setError(runTriggerErrorMessage(cause));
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
  }, []);

  const toggleAsCustomer = useCallback(() => {
    // A thread's channel is fixed at creation, so switching starts a fresh one.
    setAsCustomer((value) => !value);
    restart();
  }, [restart]);

  const awaiting = progress?.awaitingHuman ?? null;
  // The crew accepts a message whenever it is not mid-run: awaiting a human,
  // idle before the first turn, or after a turn completes (a completed run
  // leaves a stale pointer, so the next message continues the same thread —
  // §6.9). Only an in-flight run blocks the input.
  const inputEnabled = progress?.chatStatus !== 'running';
  const canStart = !progress || progress.messages.length === 0;

  return (
    /* `h-full` for the same reason the Composer carries it: a block child of
       the dock's stretched cell stops at its own content, and the column's grey
       showed below the foot. */
    <aside
      aria-label="Try your crew"
      className="flex h-full min-h-0 flex-col border-l border-line bg-surface"
    >
      {/* No heading: the Try it tab above already names this panel. */}
      <div className="flex items-center gap-2 border-b border-line px-3.5 py-2">
        {/* R2-F-004: this used to say "Draft" unconditionally, even once the
            crew had a published version — the badge now reflects reality. */}
        <span className="rounded-full bg-surface-2 px-2 py-0.5 text-xs font-medium text-ink-3">
          {publishedVersion ? `Published v${publishedVersion}` : 'Draft'}
        </span>
        <label
          className="ml-auto flex cursor-pointer items-center gap-2 text-sm text-ink-3"
          title="Run as an untrusted customer channel — side-effecting tools ask for your approval (§6.8)"
        >
          <Switch
            checked={asCustomer}
            onCheckedChange={toggleAsCustomer}
            aria-label="Chat as a customer"
          />
          Chat as a customer
        </label>
        <Button
          variant="ghost"
          size="sm"
          title="Restart conversation"
          aria-label="Restart conversation"
          onClick={restart}
        >
          <RotateCcw className="size-4" aria-hidden />
        </Button>
      </div>
      <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto px-3.5 py-3">
        {progress?.messages.length ? (
          <ChatMessageList items={progress.messages} />
        ) : (
          <div className="flex flex-col items-center gap-3 px-4 py-8 text-center">
            <h2 className="text-sm font-semibold text-ink">Talk to your draft crew</h2>
            <p className="text-sm text-ink-3">
              Replies and each member&apos;s steps stream in here as they happen.
            </p>
            <Button
              size="sm"
              disabled={pending || !canStart}
              onClick={() => void postMessage({ content: 'Hello' })}
            >
              Say hello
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
        {error && <p className="mt-2 text-sm text-danger-ink">{error}</p>}
      </div>
      <div className="border-t border-line px-3.5 py-3">
        <ChatInputBar
          enabled={inputEnabled}
          pending={pending}
          focusSignal={focusSignal}
          /* The member named only in the resting slot. Mid-conversation the
             prompt is answering the agent in front of you, and overwriting
             that with a member's name would be the panel talking about itself
             while somebody is waiting on a question. */
          placeholder={
            progress?.chatStatus === 'awaiting_human'
              ? 'Reply as the customer, or answer the agent…'
              : !inputEnabled
                ? 'Waiting for the agent…'
                : testMember
                  ? `Ask the crew to put ${testMember} to work…`
                  : 'Send a message…'
          }
          onSend={(content) => void postMessage({ content })}
        />
        <UsageFooter usage={progress?.usage ?? null} />
      </div>
    </aside>
  );
}
