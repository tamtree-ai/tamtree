// A pure reducer from §17.4 SSE payloads to the widget's chat transcript
// (P8.2). Deliberately customer-facing and minimal: it surfaces the visitor's
// own turns and the crew's streamed replies, but not the builder-facing trace
// events (`think`/`act`/`observe`) the studio panel shows — a typing indicator
// covers the gaps while the crew works. Approval gates (`awaiting_human` of
// kind `approval`) belong to an operator in the Inbox (§6.8), so the widget
// just keeps waiting; an `input` interrupt is the crew asking the visitor, and
// the composer is always open for them to answer.

export type WidgetChatStatus = 'idle' | 'running' | 'awaiting' | 'done' | 'error';

export interface WidgetChatMessage {
  id: string;
  /** §17.4's wire `seq` (or a synthesized one — see `nextSeq`), so the
   *  transcript can be sorted back into true event order after an SSE
   *  reconnect/retry delivers events out of arrival order (issues-manual #5).
   *  `token` never carries a real one (best-effort channel, no replay — TD3). */
  seq: number;
  role: 'user' | 'assistant';
  content: string;
  /** True while tokens are still streaming into an assistant message. */
  streaming?: boolean;
  /** Filenames of any uploads sent with a user turn (P8.7), shown as chips. */
  attachments?: string[];
}

export interface WidgetChatState {
  status: WidgetChatStatus;
  messages: WidgetChatMessage[];
  error: string | null;
}

const TERMINAL = new Set(['succeeded', 'failed', 'cancelled', 'timed_out']);

let idSeq = 0;
function nextId(prefix: string): string {
  idSeq += 1;
  return `${prefix}-${idSeq}`;
}

/** The sort key for a new message. A real wire `seq` (`token` excepted — see
 *  `WidgetChatMessage`) is authoritative and used as-is; anything else (a
 *  token's first bubble, the visitor's optimistic echo) is appended after
 *  whatever is already in the transcript, matching today's append-time
 *  behaviour for exactly the messages that carry no reliable ordering of
 *  their own. */
function nextSeq(messages: WidgetChatMessage[], wireSeq = 0): number {
  if (wireSeq > 0) return wireSeq;
  let max = 0;
  for (const message of messages) max = Math.max(max, message.seq);
  return max + 1;
}

export function initialChatState(): WidgetChatState {
  return { status: 'idle', messages: [], error: null };
}

/** Optimistically add the visitor's message (instant feedback on send). */
export function appendUserMessage(
  state: WidgetChatState,
  content: string,
  attachments: string[] = [],
): WidgetChatState {
  const message: WidgetChatMessage = {
    id: nextId('user'),
    seq: nextSeq(state.messages),
    role: 'user',
    content,
  };
  if (attachments.length > 0) message.attachments = attachments;
  return {
    ...state,
    status: 'running',
    messages: [...state.messages, message],
  };
}

function appendToken(messages: WidgetChatMessage[], delta: string): WidgetChatMessage[] {
  const last = messages[messages.length - 1];
  if (last?.role === 'assistant' && last.streaming) {
    return [...messages.slice(0, -1), { ...last, content: last.content + delta }];
  }
  return [
    ...messages,
    { id: nextId('assistant'), seq: nextSeq(messages), role: 'assistant', content: delta, streaming: true },
  ];
}

function finalizeStream(messages: WidgetChatMessage[]): WidgetChatMessage[] {
  const last = messages[messages.length - 1];
  if (last?.role === 'assistant' && last.streaming) {
    return [...messages.slice(0, -1), { ...last, streaming: false }];
  }
  return messages;
}

/** Stable sort into true wire order (issues-manual #5). */
function sortMessages(messages: WidgetChatMessage[]): WidgetChatMessage[] {
  return [...messages].sort((a, b) => a.seq - b.seq);
}

interface WireEvent {
  event: string;
  [key: string]: unknown;
}

function isWireEvent(data: unknown): data is WireEvent {
  return typeof data === 'object' && data !== null && typeof (data as WireEvent).event === 'string';
}

function str(value: unknown): string {
  return typeof value === 'string' ? value : '';
}

function num(value: unknown): number {
  return typeof value === 'number' ? value : 0;
}

/** Fold one already-JSON-parsed SSE `data:` payload into the chat state —
 *  issues-manual #5: sorted back into true wire order before returning, since
 *  an SSE reconnect/retry/replay can hand this one event's payload to the
 *  reducer out of the order the worker actually produced it in. */
export function applyWidgetEvent(state: WidgetChatState, data: unknown): WidgetChatState {
  const next = applyWidgetEventUnsorted(state, data);
  return next.messages === state.messages
    ? next
    : { ...next, messages: sortMessages(next.messages) };
}

function applyWidgetEventUnsorted(state: WidgetChatState, data: unknown): WidgetChatState {
  if (!isWireEvent(data)) return state;
  switch (data.event) {
    case 'token':
      return { ...state, status: 'running', messages: appendToken(state.messages, str(data.delta)) };
    case 'step_complete':
      return { ...state, messages: finalizeStream(state.messages) };
    case 'awaiting_human':
      // Keep waiting; the composer stays open so an `input` interrupt can be
      // answered. Approval gates resolve operator-side (§6.8).
      return { ...state, status: 'awaiting', messages: finalizeStream(state.messages) };
    case 'human_message': {
      // Replay after a reload re-delivers the visitor's own turn; skip it when
      // it just duplicates the message we already added optimistically.
      const content = str(data.content);
      const last = state.messages[state.messages.length - 1];
      if (last?.role === 'user' && last.content === content) return state;
      return {
        ...state,
        messages: [
          ...state.messages,
          { id: nextId('user'), seq: nextSeq(state.messages, num(data.seq)), role: 'user', content },
        ],
      };
    }
    case 'run_complete': {
      const failed = TERMINAL.has(str(data.status)) && str(data.status) !== 'succeeded';
      return {
        ...state,
        status: failed ? 'error' : 'done',
        error: failed ? 'The assistant could not complete this request.' : state.error,
        messages: finalizeStream(state.messages),
      };
    }
    case 'run_failed':
      return {
        ...state,
        status: 'error',
        error: str(data.message) || 'Something went wrong. Please try again.',
        messages: finalizeStream(state.messages),
      };
    default:
      // think / act / observe / guardrail / usage — not shown to the visitor.
      return state;
  }
}
