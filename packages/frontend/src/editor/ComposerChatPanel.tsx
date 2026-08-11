/**
 * Workflow Composer panel (§20.3, P3.3): describe a change in prose, watch the
 * agent edit the flow, get the result applied to the canvas as **one** undo
 * step.
 *
 * Two rules shape everything below:
 *
 * - **Nothing touches the canvas before `composer_done`.** The `flow_edit`
 *   chips streaming in are advisory UI; `composerResult.definition` is the
 *   authoritative product of the turn. So stopping mid-turn is always safe —
 *   there is nothing half-applied to roll back.
 * - **One apply per turn, keyed by `turnId + revision`.** `onApplyEdit` commits
 *   a single history entry, which is what makes ⌘Z restore the pre-turn canvas
 *   instead of unwinding the agent's edits one at a time.
 *
 * The transcript is local and unpersisted (D-CO4) — a composer turn is an
 * editing session, not a conversation, and writes no rows anywhere.
 */

import { useQuery } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link } from 'react-router';

import { Button } from '../components/ui/button';
import { useRunStream } from '../hooks/useRunStream';
import {
  composerErrorMessage,
  composerStreamUrl,
  postComposerMessage,
  type ComposerChatTurn,
} from '../lib/composer';
import { listModelProfiles } from '../lib/models';
import { ChatInputBar, ChatMessageList, UsageFooter } from './chat/ChatBubbles';
import {
  applyRunEvent,
  idleChatProgress,
  newRunProgress,
  nextChatSeq,
  type ChatItem,
  type ComposerResult,
  type RunProgress,
} from './run';
import type { FlowDefinition } from './types';

/** §20.3 caps the transcript at 20 turns; trim client-side so a long session
 *  never trips the server's 422 instead of just forgetting its oldest turns. */
const MAX_TRANSCRIPT_TURNS = 20;

/** How long a turn may stay silent before the panel stops believing in it.
 *
 *  Every *other* way a turn can die already closes the stream itself:
 *  `fail_composer_turn` is the workflow's backstop for a runner that crashed
 *  before it could narrate anything, including a worker lost mid-turn. The one
 *  case it cannot cover is a workflow that was never scheduled at all — no
 *  worker polling `tamtree-system`/`tq-crew` means no workflow code runs, so
 *  nothing publishes a terminal event and the panel tails an open connection
 *  indefinitely.
 *
 *  Only the *first* event is guarded. Once a turn is streaming it has a worker
 *  by definition, and a long silence mid-turn is a model thinking, not a
 *  failure — that case belongs to the activity's heartbeat timeout. Two
 *  minutes is well past a slow provider's first token and well inside the
 *  server's 12-minute execution timeout. */
const FIRST_EVENT_TIMEOUT_MS = 120_000;

export interface ComposerChatPanelProps {
  flowId: string;
  flowType: 'pipeline' | 'crew';
  /** The canvas draft as it stands *right now* — read at send time, not
   *  captured in a closure, so a turn always composes against what the user
   *  can currently see. */
  getDraft: () => FlowDefinition | null;
  selectedId: string | null;
  /** Apply the composed definition and commit exactly one history entry. */
  onApplyEdit: (definition: FlowDefinition) => void;
  /** Drives the canvas soft freeze while a turn is in flight. The turn's own
   *  abort rides along so the canvas overlay can offer ⏹ Stop too — the user
   *  is watching the graph, not the panel footer, while a turn runs. */
  onTurnActive?: (active: boolean, stop?: () => void) => void;
  /** Select a step on the canvas — an open item that names one is a link to
   *  the place the user finishes the job (§4). */
  onSelectNode?: (nodeId: string) => void;
}

const PIPELINE_EXAMPLES = [
  'Build a flow that fetches an RSS feed and posts new items to Slack',
  'Add error handling that emails me when this flow fails',
];

const CREW_EXAMPLES = [
  'Add a researcher agent that looks things up before the writer replies',
  'Give the crew a tool for searching our knowledge base',
];

/** The assistant's closing word on a turn — synthesized here rather than sent
 *  over the wire: `composer_done` carries a status and open items, not prose,
 *  and inventing prose worker-side would cost a second model call. */
function summaryMessage(result: ComposerResult): string {
  if (result.status === 'applied') {
    return result.revision === 1
      ? 'Made 1 change to your flow.'
      : `Made ${result.revision} changes to your flow.`;
  }
  if (result.status === 'no_changes') return 'I did not change anything.';
  return 'I could not finish this turn.';
}

/** Attach each open item to the step it is about, so it can be clicked.
 *
 *  Every item the worker writes leads with the node id — "slack_1 needs a
 *  slack_api credential", "code_1 was not test-run: …". Matching that first
 *  token against the definition's own ids (rather than pattern-matching the
 *  prose) is what keeps a sentence that merely starts with a word from
 *  pretending to be a link to a step that does not exist. */
function locateOpenItems(
  openItems: string[],
  definition: FlowDefinition | null,
): { text: string; nodeId: string | null }[] {
  const ids = new Set((definition?.nodes ?? []).map((node) => node.id));
  return openItems.map((text) => {
    const head = text.split(/[\s:]/, 1)[0] ?? '';
    return { text, nodeId: ids.has(head) ? head : null };
  });
}

/** The prior turns sent back as context, newest-last and capped. Only real
 *  conversation carries over — the edit chips are UI, and the worker already
 *  has the definition they describe. */
function transcriptFor(messages: ChatItem[]): ComposerChatTurn[] {
  const turns: ComposerChatTurn[] = [];
  for (const item of messages) {
    if (item.type === 'user' || item.type === 'assistant') {
      turns.push({ role: item.type, content: item.content });
    }
  }
  return turns.slice(-MAX_TRANSCRIPT_TURNS);
}

export function ComposerChatPanel({
  flowId,
  flowType,
  getDraft,
  selectedId,
  onApplyEdit,
  onTurnActive,
  onSelectNode,
}: ComposerChatPanelProps) {
  const [progress, setProgress] = useState<RunProgress | null>(null);
  const [turnId, setTurnId] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [profileId, setProfileId] = useState<string | null>(null);
  const [prefill, setPrefill] = useState<{ text: string; nonce: number }>({ text: '', nonce: 0 });
  const scrollRef = useRef<HTMLDivElement>(null);

  const turnIdRef = useRef<string | null>(null);
  turnIdRef.current = turnId;
  const onApplyEditRef = useRef(onApplyEdit);
  onApplyEditRef.current = onApplyEdit;
  const onTurnActiveRef = useRef(onTurnActive);
  onTurnActiveRef.current = onTurnActive;
  const selectedIdRef = useRef(selectedId);
  selectedIdRef.current = selectedId;
  const getDraftRef = useRef(getDraft);
  getDraftRef.current = getDraft;

  const profiles = useQuery({ queryKey: ['model-profiles'], queryFn: listModelProfiles });
  const items = useMemo(() => profiles.data?.items ?? [], [profiles.data]);
  const defaultProfileId = useMemo(
    () => items.find((item) => item.is_default)?.id ?? items[0]?.id ?? null,
    [items],
  );
  const activeProfileId = profileId ?? defaultProfileId;
  const hasProfiles = items.length > 0;

  const streamUrl = useMemo(
    () => (turnId ? composerStreamUrl(flowId, turnId) : undefined),
    [flowId, turnId],
  );

  const endTurn = useCallback(() => {
    setTurnId(null);
    onTurnActiveRef.current?.(false);
  }, []);

  /** Abandon the turn: close the stream and drop any result that had landed but
   *  not yet been applied. The canvas is untouched by construction — nothing is
   *  applied before `composer_done` — so there is nothing to roll back. */
  const stop = useCallback(() => {
    setProgress((current) =>
      current ? { ...current, chatStatus: 'idle', composerResult: undefined } : current,
    );
    endTurn();
  }, [endTurn]);

  const sawEventRef = useRef(false);

  useRunStream(turnId, {
    streamUrl,
    onEvent: (data) => {
      sawEventRef.current = true;
      setProgress((current) => {
        // A late frame from a turn the user stopped must not resurrect it.
        if (!current || current.runId !== turnIdRef.current) return current;
        return applyRunEvent(current, data);
      });
    },
    onTerminal: endTurn,
  });

  // A turn that never says anything at all is a turn nobody picked up — end it
  // rather than spinning on "Composer is editing…" forever.
  useEffect(() => {
    if (!turnId) return;
    sawEventRef.current = false;
    const timer = setTimeout(() => {
      if (sawEventRef.current) return;
      setError(composerErrorMessage({ code: 'unavailable' }));
      setProgress((current) => (current ? { ...current, chatStatus: 'idle' } : current));
      endTurn();
    }, FIRST_EVENT_TIMEOUT_MS);
    return () => clearTimeout(timer);
  }, [turnId, endTurn]);

  // One apply per (turn, revision). The reducer records `composerResult`; this
  // is where it reaches the canvas, exactly once, even if the effect re-runs.
  const appliedKeyRef = useRef<string | null>(null);
  const result = progress?.composerResult;
  const resultRunId = progress?.runId;
  useEffect(() => {
    if (!result || !resultRunId) return;
    const key = `${resultRunId}:${result.revision}`;
    if (appliedKeyRef.current === key) return;
    appliedKeyRef.current = key;
    if (result.status === 'applied' && result.definition) {
      onApplyEditRef.current(result.definition);
    }
    setProgress((current) => {
      if (!current) return current;
      const closing: ChatItem[] = [
        {
          id: `composer-summary-${key}`,
          seq: nextChatSeq(current.messages),
          type: 'assistant',
          content: summaryMessage(result),
        },
      ];
      if (result.openItems.length > 0) {
        closing.push({
          id: `composer-open-items-${key}`,
          seq: nextChatSeq([...current.messages, ...closing]),
          type: 'open_items',
          // Resolved against the definition this turn produced, falling back to
          // the canvas draft when the turn changed nothing.
          items: locateOpenItems(result.openItems, result.definition ?? getDraftRef.current()),
        });
      }
      return { ...current, messages: [...current.messages, ...closing] };
    });
  }, [result, resultRunId]);

  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    if (typeof el.scrollTo === 'function') {
      el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' });
    } else {
      el.scrollTop = el.scrollHeight;
    }
  }, [progress?.messages.length]);

  const send = useCallback(
    async (content: string) => {
      const definition = getDraftRef.current();
      if (!definition) return;
      setPending(true);
      setError(null);

      const priorMessages = progress?.messages ?? [];
      const userItem: ChatItem = {
        id: `optimistic-${Date.now()}`,
        seq: nextChatSeq(priorMessages),
        type: 'user',
        content,
      };
      setProgress((current) => ({
        ...(current ?? idleChatProgress()),
        chatStatus: 'running',
        messages: [...priorMessages, userItem],
      }));

      try {
        const accepted = await postComposerMessage(flowId, {
          content,
          definition,
          messages: transcriptFor(priorMessages),
          selected_node_id: selectedIdRef.current,
          model_profile_id: activeProfileId,
        });
        setProgress((current) => ({
          ...newRunProgress(accepted.turn_id),
          messages: current ? current.messages : [userItem],
          usage: current?.usage ?? null,
        }));
        setTurnId(accepted.turn_id);
        onTurnActiveRef.current?.(true, stop);
      } catch (cause: unknown) {
        setError(composerErrorMessage(cause));
        setProgress((current) => (current ? { ...current, chatStatus: 'idle' } : current));
      } finally {
        setPending(false);
      }
    },
    [flowId, activeProfileId, progress?.messages, stop],
  );

  const busy = turnId !== null;
  const messages = progress?.messages ?? [];
  const examples = flowType === 'crew' ? CREW_EXAMPLES : PIPELINE_EXAMPLES;

  return (
    <aside className="flex min-h-0 flex-col border-l border-hairline bg-surface">
      <div className="flex items-center gap-2 border-b border-hairline px-3.5 py-2.5">
        <h2 className="text-[13.5px] font-semibold text-ink">Composer</h2>
        {hasProfiles && (
          <select
            className="ml-auto max-w-[45%] truncate rounded-[8px] border border-hairline-2 bg-nested px-2 py-1 text-[12px] text-ink"
            aria-label="Model"
            value={activeProfileId ?? ''}
            disabled={busy}
            onChange={(event) => setProfileId(event.target.value)}
          >
            {items.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        )}
      </div>

      <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto px-3.5 py-3">
        {!hasProfiles && !profiles.isLoading ? (
          <div className="flex flex-col items-center justify-center rounded border border-dashed border-hairline-2 bg-surface px-6 py-12 text-center">
            <p className="text-sm text-ink-2">No models yet.</p>
            <p className="mt-1 text-xs text-ink-3">
              The Composer runs on your own model profiles.
            </p>
            <Link className="mt-4 text-[13px] font-medium text-brand-ink underline" to="/models">
              Add a model →
            </Link>
          </div>
        ) : messages.length === 0 ? (
          <div className="space-y-3">
            <p className="text-[13px] text-ink-3">
              Describe what this flow should do and the Composer will build it on the canvas.
              Every turn is one undo away.
            </p>
            <div className="flex flex-col items-start gap-1.5">
              {examples.map((example, index) => (
                <button
                  key={example}
                  type="button"
                  className="rounded-[9px] border border-hairline-2 bg-surface-2 px-2.5 py-1.5 text-left text-[12px] text-ink-2 hover:bg-hover"
                  onClick={() => setPrefill({ text: example, nonce: index + prefill.nonce + 1 })}
                >
                  {example}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <ChatMessageList items={messages} onSelectNode={onSelectNode} />
        )}
        {error && <p className="mt-2 text-[12.5px] text-critical-ink">{error}</p>}
      </div>

      <div className="border-t border-hairline px-3.5 py-3">
        {busy && (
          <div className="mb-2 flex items-center gap-2 text-[12px] text-ink-3">
            <span className="animate-pulse">Composer is editing…</span>
            <Button variant="ghost" size="sm" className="ml-auto" onClick={stop}>
              ⏹ Stop
            </Button>
          </div>
        )}
        <ChatInputBar
          enabled={hasProfiles && !busy}
          pending={pending}
          prefill={prefill}
          placeholder={
            !hasProfiles
              ? 'Add a model profile to use the Composer'
              : busy
                ? 'Composer is editing…'
                : 'Describe a change…'
          }
          onSend={(content) => void send(content)}
        />
        <UsageFooter usage={progress?.usage ?? null} />
      </div>
    </aside>
  );
}
