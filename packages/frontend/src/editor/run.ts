/**
 * Run progress over §17.4 SSE events (P2.6 + P4.6). `applyRunEvent` is a pure
 * reducer from wire payloads to per-node run state and the crew chat transcript
 * — the canvas rings, output drawer, and chat panel all read `RunProgress`.
 */

import type { RunStatus } from './types';

export interface NodeRunState {
  status: RunStatus;
  outputRef: string | null;
  durationMs: number | null;
  stepStatus: string | null;
}

export type ChatRunStatus = 'idle' | 'running' | 'awaiting_human' | 'succeeded' | 'failed';

export interface PendingTool {
  name: string;
  args: Record<string, unknown>;
}

export interface AwaitingHumanState {
  kind: 'input' | 'approval';
  prompt: string;
  pendingTool: PendingTool | null;
}

export type ChatItem =
  | { id: string; type: 'user'; content: string }
  | { id: string; type: 'assistant'; content: string; streaming?: boolean }
  | { id: string; type: 'think'; iteration: number; summary: string }
  | { id: string; type: 'act'; iteration: number; actType: 'tool' | 'delegate'; target: string }
  | { id: string; type: 'observe'; iteration: number; summary: string; member?: string | null }
  | {
      id: string;
      type: 'guardrail';
      rule: string;
      action: string;
      detail: string | null;
      iteration: number;
    }
  | { id: string; type: 'banner'; status: 'succeeded' | 'failed'; message?: string }
  // CW7: a placeholder left in place of an answer an async guardrail retracted.
  | { id: string; type: 'retracted' };

export interface UsageState {
  tokensIn: number;
  tokensOut: number;
  costUsd: number;
}

export interface RunProgress {
  runId: string;
  status: 'running' | 'succeeded' | 'failed';
  nodes: Record<string, NodeRunState>;
  error: string | null;
  chatStatus: ChatRunStatus;
  messages: ChatItem[];
  awaitingHuman: AwaitingHumanState | null;
  usage: UsageState | null;
}

/** §17.4 wire shapes, narrowed to the fields the editor consumes. */
interface StepStartPayload {
  event: 'step_start';
  step_id: string;
}
interface StepCompletePayload {
  event: 'step_complete';
  step_id: string;
  status: string;
  duration_ms: number;
  output_ref: string | null;
}
interface RunCompletePayload {
  event: 'run_complete';
  status: string;
}
interface RunFailedPayload {
  event: 'run_failed';
  error_code: string;
  message: string;
}
interface TokenPayload {
  event: 'token';
  step_id: string;
  delta: string;
}
interface ThinkPayload {
  event: 'think';
  iteration: number;
  summary: string;
}
interface ActPayload {
  event: 'act';
  iteration: number;
  act_type: 'tool' | 'delegate';
  target: string;
}
interface ObservePayload {
  event: 'observe';
  iteration: number;
  summary: string;
  member?: string | null; // CW5: the crew member this result is attributed to
}
interface AwaitingHumanPayload {
  event: 'awaiting_human';
  kind: 'input' | 'approval';
  prompt: string;
  payload: { name?: string; args?: Record<string, unknown> } | null;
}
interface HumanMessagePayload {
  event: 'human_message';
  content: string;
}
interface GuardrailPayload {
  event: 'guardrail';
  rule: string;
  action: string;
  detail: string | null;
  iteration?: number;
  retracted_step_id?: string | null; // CW7: retract the flagged streamed answer
}
interface UsagePayload {
  event: 'usage';
  tokens_in: number;
  tokens_out: number;
  cost_usd: number;
}

type KnownEvent =
  | StepStartPayload
  | StepCompletePayload
  | RunCompletePayload
  | RunFailedPayload
  | TokenPayload
  | ThinkPayload
  | ActPayload
  | ObservePayload
  | AwaitingHumanPayload
  | HumanMessagePayload
  | GuardrailPayload
  | UsagePayload;

let chatSeq = 0;
function chatId(prefix: string): string {
  chatSeq += 1;
  return `${prefix}-${chatSeq}`;
}

export function newRunProgress(runId: string): RunProgress {
  return {
    runId,
    status: 'running',
    nodes: {},
    error: null,
    chatStatus: 'running',
    messages: [],
    awaitingHuman: null,
    usage: null,
  };
}

/** Idle chat transcript before the first crew test message lands. */
export function idleChatProgress(): RunProgress {
  return {
    runId: '',
    status: 'running',
    nodes: {},
    error: null,
    chatStatus: 'idle',
    messages: [],
    awaitingHuman: null,
    usage: null,
  };
}

const KNOWN_EVENTS = new Set([
  'step_start',
  'step_complete',
  'run_complete',
  'run_failed',
  'token',
  'think',
  'act',
  'observe',
  'awaiting_human',
  'human_message',
  'guardrail',
  'usage',
]);

function isKnownEvent(data: unknown): data is KnownEvent {
  return (
    typeof data === 'object' &&
    data !== null &&
    'event' in data &&
    KNOWN_EVENTS.has(String((data as { event: unknown }).event))
  );
}

function pendingToolFromPayload(
  payload: AwaitingHumanPayload['payload'],
): PendingTool | null {
  if (!payload?.name) return null;
  return { name: payload.name, args: payload.args ?? {} };
}

function appendToken(messages: ChatItem[], delta: string): ChatItem[] {
  const last = messages[messages.length - 1];
  if (last?.type === 'assistant' && last.streaming) {
    return [
      ...messages.slice(0, -1),
      { ...last, content: last.content + delta },
    ];
  }
  return [...messages, { id: chatId('assistant'), type: 'assistant', content: delta, streaming: true }];
}

function finalizeAssistantStream(messages: ChatItem[]): ChatItem[] {
  const last = messages[messages.length - 1];
  if (last?.type === 'assistant' && last.streaming) {
    return [...messages.slice(0, -1), { ...last, streaming: false }];
  }
  return messages;
}

/** CW7: replace the most recent assistant answer with a retracted placeholder
 * (the crew streams all answers under one `crew` step, so the flagged content
 * is the latest assistant bubble). No-op when there is no assistant bubble. */
function retractLastAssistant(messages: ChatItem[]): ChatItem[] {
  for (let i = messages.length - 1; i >= 0; i -= 1) {
    if (messages[i].type === 'assistant') {
      const next = [...messages];
      next[i] = { id: messages[i].id, type: 'retracted' };
      return next;
    }
  }
  return messages;
}

function parseHumanContent(content: string): string {
  try {
    const parsed = JSON.parse(content) as { message?: string; decision?: string };
    if (parsed.decision) return parsed.message?.trim() || parsed.decision;
  } catch {
    /* plain text */
  }
  return content;
}

/** Fold one SSE `data:` payload (already JSON-parsed) into the progress. */
export function applyRunEvent(progress: RunProgress, data: unknown): RunProgress {
  if (!isKnownEvent(data)) return progress;
  switch (data.event) {
    case 'step_start':
      return {
        ...progress,
        nodes: {
          ...progress.nodes,
          [data.step_id]: {
            status: 'running',
            outputRef: null,
            durationMs: null,
            stepStatus: null,
          },
        },
      };
    case 'step_complete':
      return {
        ...progress,
        messages: finalizeAssistantStream(progress.messages),
        nodes: {
          ...progress.nodes,
          [data.step_id]: {
            status: data.status === 'succeeded' ? 'succeeded' : 'failed',
            outputRef: data.output_ref,
            durationMs: data.duration_ms,
            stepStatus: data.status,
          },
        },
      };
    case 'run_complete': {
      const terminal = data.status === 'succeeded' ? 'succeeded' : 'failed';
      return {
        ...progress,
        status: terminal,
        chatStatus: terminal,
        awaitingHuman: null,
        messages: [
          ...finalizeAssistantStream(progress.messages),
          {
            id: chatId('banner'),
            type: 'banner',
            status: terminal,
          },
        ],
      };
    }
    case 'run_failed':
      return {
        ...progress,
        status: 'failed',
        chatStatus: 'failed',
        error: data.message,
        awaitingHuman: null,
        messages: [
          ...finalizeAssistantStream(progress.messages),
          { id: chatId('banner'), type: 'banner', status: 'failed', message: data.message },
        ],
      };
    case 'token':
      return {
        ...progress,
        chatStatus: 'running',
        awaitingHuman: null,
        messages: appendToken(progress.messages, data.delta),
      };
    case 'think':
      return {
        ...progress,
        chatStatus: 'running',
        awaitingHuman: null,
        messages: [
          ...finalizeAssistantStream(progress.messages),
          {
            id: chatId('think'),
            type: 'think',
            iteration: data.iteration,
            summary: data.summary,
          },
        ],
      };
    case 'act':
      return {
        ...progress,
        chatStatus: 'running',
        awaitingHuman: null,
        messages: [
          ...finalizeAssistantStream(progress.messages),
          {
            id: chatId('act'),
            type: 'act',
            iteration: data.iteration,
            actType: data.act_type,
            target: data.target,
          },
        ],
      };
    case 'observe':
      return {
        ...progress,
        chatStatus: 'running',
        messages: [
          ...finalizeAssistantStream(progress.messages),
          {
            id: chatId('observe'),
            type: 'observe',
            iteration: data.iteration,
            summary: data.summary,
            member: data.member ?? null,
          },
        ],
      };
    case 'awaiting_human':
      return {
        ...progress,
        chatStatus: 'awaiting_human',
        awaitingHuman: {
          kind: data.kind,
          prompt: data.prompt,
          pendingTool: pendingToolFromPayload(data.payload),
        },
        messages: finalizeAssistantStream(progress.messages),
      };
    case 'human_message':
      return {
        ...progress,
        chatStatus: 'running',
        awaitingHuman: null,
        messages: [
          ...progress.messages,
          {
            id: chatId('user'),
            type: 'user',
            content: parseHumanContent(data.content),
          },
        ],
      };
    case 'guardrail': {
      // CW7: a `retract_and_regenerate` decision pulls the flagged answer off
      // the surface, then leaves the guardrail badge explaining why.
      const base = data.retracted_step_id
        ? retractLastAssistant(progress.messages)
        : progress.messages;
      return {
        ...progress,
        messages: [
          ...base,
          {
            id: chatId('guardrail'),
            type: 'guardrail',
            rule: data.rule,
            action: data.action,
            detail: data.detail,
            iteration: data.iteration ?? 0,
          },
        ],
      };
    }
    case 'usage':
      return {
        ...progress,
        usage: {
          tokensIn: data.tokens_in,
          tokensOut: data.tokens_out,
          costUsd: data.cost_usd,
        },
      };
  }
}

export const TERMINAL_RUN_STATUSES = new Set(['succeeded', 'failed']);
