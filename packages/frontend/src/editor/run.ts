/**
 * Run progress over §17.4 SSE events (P2.6 + P4.6). `applyRunEvent` is a pure
 * reducer from wire payloads to per-node run state and the crew chat transcript
 * — the canvas rings, output drawer, and chat panel all read `RunProgress`.
 */

import type { FlowDefinition, RunStatus } from './types';

export interface NodeRunState {
  status: RunStatus;
  outputRef: string | null;
  durationMs: number | null;
  stepStatus: string | null;
  /** Why this step failed, from `run_failed`'s `message` when the worker
   *  blamed this node (`node_id`). Null everywhere else — including on a
   *  `step_complete` failure, which carries no reason on the wire. The canvas
   *  shows this beside the failed tile; without it the tile can only say
   *  "something here went wrong", which is not worth a colour. */
  error: string | null;
}

export type ChatRunStatus =
  | 'idle'
  | 'running'
  | 'awaiting_human'
  | 'succeeded'
  | 'failed'
  | 'cancelled';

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
  | { id: string; type: 'banner'; status: 'succeeded' | 'failed' | 'cancelled'; message?: string }
  // CW7: a placeholder left in place of an answer an async guardrail retracted.
  | { id: string; type: 'retracted' }
  // §20.3: one edit the composer applied to its working copy — advisory chip
  // UI. The authoritative result of the turn is `composerResult.definition`.
  | { id: string; type: 'flow_edit'; op: string; summary: string; revision: number }
  // §20.3 phase 4 §4: what the user still has to finish. `nodeId` is resolved
  // by the panel against the applied definition — an item naming a real step
  // becomes a chip that selects it, landing the user on the param panel where
  // the job actually gets done.
  | { id: string; type: 'open_items'; items: { text: string; nodeId: string | null }[] };

export interface UsageState {
  tokensIn: number;
  tokensOut: number;
  costUsd: number;
}

/**
 * §20.3: the finished product of a composer turn. The reducer only *records*
 * it — applying a definition touches the canvas, which is an effect, so the
 * panel does that once per `turnId + revision` and the reducer stays pure.
 */
export interface ComposerResult {
  status: 'applied' | 'no_changes' | 'failed';
  definition: FlowDefinition | null;
  openItems: string[];
  revision: number;
}

export interface RunProgress {
  runId: string;
  status: 'running' | 'succeeded' | 'failed' | 'cancelled';
  /** When the client started this run (`Date.now()`), so elapsed time is a
   *  measured fact rather than something inferred from step durations. The
   *  wire carries no start timestamp the editor can trust for this — the
   *  worker's clock is not the viewer's. */
  startedAt: number;
  /** When the terminal event arrived, or null while the run is in flight. A
   *  finished run's elapsed time is a fixed number; without this the readout
   *  would keep counting whenever anything else re-rendered it. */
  endedAt: number | null;
  /** Steps in the flow *as submitted*. Fixed at run start on purpose: the live
   *  canvas is editable mid-run, and letting it drive the denominator would
   *  move "3 of 5" to "3 of 6" because someone dropped a node while watching.
   *  It also means the header chip and the canvas bar cannot disagree. */
  totalSteps: number;
  nodes: Record<string, NodeRunState>;
  error: string | null;
  chatStatus: ChatRunStatus;
  messages: ChatItem[];
  awaitingHuman: AwaitingHumanState | null;
  usage: UsageState | null;
  composerResult?: ComposerResult;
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
  /**
   * T3.1: blame and its support handle, as the worker classified them. All
   * optional: a run that failed before this shipped carries none of them, so
   * readers derive the category from `error_code` rather than assume it is
   * here.
   */
  category?: string;
  ref?: string | null;
  node_id?: string | null;
  attempt?: number;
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
interface FlowEditPayload {
  event: 'flow_edit';
  op: string;
  node_id: string | null;
  summary: string;
  revision: number;
}
interface ComposerDonePayload {
  event: 'composer_done';
  status: 'applied' | 'no_changes' | 'failed';
  definition: FlowDefinition | null;
  open_items: string[];
  revision: number;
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
  | UsagePayload
  | FlowEditPayload
  | ComposerDonePayload;

let chatSeq = 0;
function chatId(prefix: string): string {
  chatSeq += 1;
  return `${prefix}-${chatSeq}`;
}

export function newRunProgress(
  runId: string,
  totalSteps = 0,
  startedAt: number = Date.now(),
): RunProgress {
  return {
    runId,
    startedAt,
    endedAt: null,
    totalSteps,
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
export function idleChatProgress(startedAt: number = Date.now()): RunProgress {
  return {
    runId: '',
    startedAt,
    endedAt: null,
    totalSteps: 0,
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
  'flow_edit',
  'composer_done',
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

/** R2-F-003: both chat panels append an optimistic `optimistic-…` user item
 *  the moment a message is sent, before the server has echoed it back over
 *  SSE. Nothing reconciled the two, so every user turn printed twice. Replace
 *  the trailing optimistic item when this `human_message` matches what it
 *  held; otherwise (no optimistic item, or the content genuinely differs —
 *  e.g. a decision posted with no local echo) append as before. */
function reconcileHumanMessage(messages: ChatItem[], content: string): ChatItem[] {
  const last = messages.at(-1);
  if (last?.type === 'user' && last.id.startsWith('optimistic-') && last.content === content) {
    return [...messages.slice(0, -1), { id: chatId('user'), type: 'user', content }];
  }
  return [...messages, { id: chatId('user'), type: 'user', content }];
}

/** Injectable clock, so the reducer stays deterministic under test. */
let now = (): number => Date.now();

/** Test seam: pin the clock `applyRunEvent` stamps terminal events with. */
export function setRunClock(clock: () => number): void {
  now = clock;
}

/** Attach a run-level failure reason to the node the worker blamed. */
function blameNode(
  nodes: Record<string, NodeRunState>,
  nodeId: string | null | undefined,
  message: string,
): Record<string, NodeRunState> {
  if (!nodeId) return nodes;
  const existing = nodes[nodeId];
  return {
    ...nodes,
    [nodeId]: {
      status: 'failed',
      outputRef: existing?.outputRef ?? null,
      durationMs: existing?.durationMs ?? null,
      stepStatus: existing?.stepStatus ?? null,
      error: message,
    },
  };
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
            error: null,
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
            error: null,
          },
        },
      };
    case 'run_complete': {
      // A stopped run is not a fault — collapsing it into 'failed' would put
      // the red banner and "Run failed" copy on a run that ended exactly the
      // way the person who stopped it asked for.
      const terminal =
        data.status === 'succeeded'
          ? 'succeeded'
          : data.status === 'cancelled'
            ? 'cancelled'
            : 'failed';
      return {
        ...progress,
        status: terminal,
        endedAt: now(),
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
        endedAt: now(),
        chatStatus: 'failed',
        error: data.message,
        /* T3.1 gives `run_failed` the node it blamed. That was being dropped:
           the reason reached the chat banner but never the step it was about,
           so the canvas could only colour a tile red. Fold it onto that node —
           and mark it failed, since a run can die before the step ever emits a
           `step_complete`. `node_id` is optional (runs from before T3.1 carry
           none), so a payload without it leaves the node map alone. */
        nodes: blameNode(progress.nodes, data.node_id, data.message),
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
        messages: reconcileHumanMessage(progress.messages, parseHumanContent(data.content)),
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
    case 'flow_edit':
      // Chip strip only. The canvas is not touched until `composer_done`, so a
      // turn the user stops mid-way leaves their draft exactly as it was.
      return {
        ...progress,
        chatStatus: 'running',
        messages: [
          ...finalizeAssistantStream(progress.messages),
          {
            id: chatId('flow-edit'),
            type: 'flow_edit',
            op: data.op,
            summary: data.summary,
            revision: data.revision,
          },
        ],
      };
    case 'composer_done':
      // Recorded, not applied — see `ComposerResult`. `run_complete` /
      // `run_failed` still follows and is what closes the stream.
      return {
        ...progress,
        messages: finalizeAssistantStream(progress.messages),
        composerResult: {
          status: data.status,
          definition: data.definition,
          openItems: data.open_items,
          revision: data.revision,
        },
      };
  }
}

export const TERMINAL_RUN_STATUSES = new Set(['succeeded', 'failed']);
