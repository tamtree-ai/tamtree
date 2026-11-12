// A pure reducer from §17.4 SSE payloads to the widget's chat transcript
// (P8.2). Deliberately customer-facing and minimal: it surfaces the visitor's
// own turns and the crew's streamed replies, but not the builder-facing trace
// events (`think`/`act`/`observe`) the studio panel shows in full — a typing
// indicator covers the gaps while the crew works, at the `'minimal'`
// transparency tier (the only tier `applyWidgetEvent`'s callers used before
// T3.4, so its default keeps every existing widget byte-identical).
//
// T3.1/T3.2 (Phase 3) add one more tier, `'grounded'`, that surfaces a
// transient *presence* signal off those same events — never a trace log, never
// the model's own reasoning text, just "what's happening now": see `step` and
// `notice` on `WidgetChatState`.
//
// The one place it is not minimal (at either tier) is `awaiting_human`. The
// two interrupt kinds (§6.8) are the same wire frame but not the same
// situation, and this reducer used to collapse both into an undifferentiated
// wait: a visitor being asked a question saw the same typing dots as a
// visitor whose request was parked for operator review, and neither knew
// which. It now branches — see `WidgetInterrupt` for what each kind is
// allowed to tell them, and why approval authority is not one of those things.

import type { WidgetTransparency } from './types';

export type WidgetChatStatus = 'idle' | 'running' | 'awaiting' | 'done' | 'error';

/** T3.1's transient "what's happening now" signal — the `'grounded'` tier
 *  only. Not a trace log: one label, replaced by the next `think`/`act` and
 *  cleared on `observe`/`step_complete`, with no history kept. */
export interface WidgetStep {
  label: string;
}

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
  /** Chat midturn message B6: sent while the assistant was still answering,
   *  and waiting behind that turn. Shown last, with a label, until its own
   *  turn — or the running one — takes it. */
  queued?: boolean;
  /** The server's id for a user message, once it has answered the send. */
  messageId?: string;
  /** knowledge-plugins E2: the passages an assistant answer cites as `[n]`. */
  citations?: WidgetCitation[];
}

/** One cited passage, as the run's `citations` event carries it. */
export interface WidgetCitation {
  n: number;
  title?: string;
  uri?: string;
  page?: number;
  snippet?: string;
  image_ref?: string;
}

/** The event's citations, keeping only well-formed entries. */
export function parseCitations(value: unknown): WidgetCitation[] {
  if (!Array.isArray(value)) return [];
  const out: WidgetCitation[] = [];
  for (const entry of value) {
    if (typeof entry !== 'object' || entry === null) continue;
    const raw = entry as Record<string, unknown>;
    if (typeof raw.n !== 'number' || !Number.isInteger(raw.n)) continue;
    out.push({
      n: raw.n,
      title: typeof raw.title === 'string' ? raw.title : undefined,
      uri: typeof raw.uri === 'string' ? raw.uri : undefined,
      page: typeof raw.page === 'number' ? raw.page : undefined,
      snippet: typeof raw.snippet === 'string' ? raw.snippet : undefined,
      image_ref: typeof raw.image_ref === 'string' ? raw.image_ref : undefined,
    });
  }
  return out;
}

/** `Handbook, p. 4`: a citation's short label, for a marker's tooltip. */
export function citationLabel(citation: WidgetCitation): string {
  const name = citation.title || citation.uri || `Source ${citation.n}`;
  return citation.page !== undefined ? `${name}, p. ${citation.page}` : name;
}

/** Attach citations to the latest assistant answer, which they follow. */
function attachCitations(
  messages: WidgetChatMessage[],
  citations: WidgetCitation[],
): WidgetChatMessage[] {
  if (!citations.length) return messages;
  for (let i = messages.length - 1; i >= 0; i -= 1) {
    if (messages[i].role === 'assistant') {
      const next = messages.slice();
      next[i] = { ...messages[i], citations };
      return next;
    }
  }
  return messages;
}

/** A §6.8 interrupt the run is currently parked on. Transient — it exists only
 *  while the run is actually waiting, and clears as soon as the run moves
 *  again. The two kinds carry two different authority models:
 *
 *  - `input` — `request_human_input`, the crew asking *this visitor*. The
 *    question is theirs, so it joins the transcript as an ordinary assistant
 *    turn; `choices` (optional) is the structured shape of an answer they
 *    already had the authority to give, rendered as buttons.
 *  - `approval` — a side-effecting tool call parked for an operator in the
 *    Inbox (SEC-F3). The visitor is the untrusted party whose message
 *    triggered that call, so they get told a review is happening and nothing
 *    more: no prompt text (it describes the tool call), and no
 *    approve/reject/edit affordance at any transparency tier, ever. Their one
 *    authority here is withdrawing their own request — the cancel. */
export interface WidgetInterrupt {
  kind: 'input' | 'approval';
  /** The question, for `input` only. Deliberately empty for `approval`. */
  prompt: string;
  /** Offered answers for an `input` interrupt. Free text still works. */
  choices?: string[];
  /** Set locally the moment the visitor picks a choice, so the buttons stop
   *  being clickable immediately rather than lingering as a stale affordance
   *  until the run's reply streams back. */
  chosen?: string;
}

export interface WidgetChatState {
  status: WidgetChatStatus;
  messages: WidgetChatMessage[];
  error: string | null;
  interrupt: WidgetInterrupt | null;
  /** T3.1, `'grounded'` tier only — always `null` at `'minimal'`. */
  step: WidgetStep | null;
  /** T3.2, `'grounded'` tier only — always `null` at `'minimal'`. Cleared when
   *  the visitor sends their next message (`appendUserMessage`), not on a
   *  timer: it is meant to be read, not to flash past. */
  notice: string | null;
  /** Chat midturn message B6: what the followed run's wire `seq` is shifted
   *  by. Every chat turn is its own run and §17.4's `seq` restarts at 1 on
   *  each, so without it a later turn's events sorted in among the earlier
   *  turn's. Set by `followNextRun`; absent means 0. */
  seqBase?: number;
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
  return { status: 'idle', messages: [], error: null, interrupt: null, step: null, notice: null };
}

/** Record the visitor's pick on the live interrupt. Called on tap, not on a
 *  wire event: the answer itself goes out through the ordinary send path (it
 *  is a real message on the run), and this just retires the buttons. */
export function resolveInterrupt(state: WidgetChatState, choice: string): WidgetChatState {
  if (!state.interrupt || state.interrupt.chosen !== undefined) return state;
  return { ...state, interrupt: { ...state.interrupt, chosen: choice } };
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
    // A fresh turn retires the previous turn's guardrail notice — it was
    // meant to be read, not carried forward indefinitely.
    notice: null,
    messages: [...state.messages, message],
  };
}

/** The newest message that isn't waiting in the queue (B6): a queued
 *  message sits last, below the reply it was sent during, and must not
 *  split that reply in two. */
function lastLiveIndex(messages: WidgetChatMessage[]): number {
  for (let i = messages.length - 1; i >= 0; i -= 1) if (!messages[i].queued) return i;
  return -1;
}

function replaceAt(
  messages: WidgetChatMessage[],
  i: number,
  message: WidgetChatMessage,
): WidgetChatMessage[] {
  const next = [...messages];
  next[i] = message;
  return next;
}

function appendToken(messages: WidgetChatMessage[], delta: string): WidgetChatMessage[] {
  const i = lastLiveIndex(messages);
  const last = messages[i];
  if (last?.role === 'assistant' && last.streaming) {
    return replaceAt(messages, i, { ...last, content: last.content + delta });
  }
  return [
    ...messages,
    { id: nextId('assistant'), seq: nextSeq(messages), role: 'assistant', content: delta, streaming: true },
  ];
}

function finalizeStream(messages: WidgetChatMessage[]): WidgetChatMessage[] {
  const i = lastLiveIndex(messages);
  const last = messages[i];
  if (last?.role === 'assistant' && last.streaming) {
    return replaceAt(messages, i, { ...last, streaming: false });
  }
  return messages;
}

/** Stable sort into true wire order (issues-manual #5). */
function sortMessages(messages: WidgetChatMessage[]): WidgetChatMessage[] {
  // A queued message stays below everything still arriving for the turn in
  // front of it.
  return [...messages].sort((a, b) => Number(!!a.queued) - Number(!!b.queued) || a.seq - b.seq);
}

/** Start following the next turn's run: its wire `seq` is shifted past the
 *  transcript so far (see `seqBase`). */
export function followNextRun(state: WidgetChatState): WidgetChatState {
  return { ...state, seqBase: nextSeq(state.messages) - 1 };
}

/** Record the server's answer to a send on the visitor's newest message with
 *  this text, marking it queued when it waits behind the running turn. */
export function settleUserMessage(
  state: WidgetChatState,
  content: string,
  messageId: string,
  queued: boolean,
): WidgetChatState {
  for (let i = state.messages.length - 1; i >= 0; i -= 1) {
    const message = state.messages[i];
    if (message.role === 'user' && message.content === content && !message.messageId) {
      const messages = [...state.messages];
      messages[i] = queued ? { ...message, messageId, queued } : { ...message, messageId };
      return { ...state, messages: sortMessages(messages) };
    }
  }
  return state;
}

/** A queued message's turn took it: it joins the transcript here, after
 *  what has arrived so far. */
export function unqueueMessage(state: WidgetChatState, messageId: string): WidgetChatState {
  const i = state.messages.findIndex((m) => m.messageId === messageId && m.queued);
  if (i < 0) return state;
  const rest = state.messages.filter((_, at) => at !== i);
  const message = { ...state.messages[i], queued: false, seq: nextSeq(rest) };
  return { ...state, messages: sortMessages([...rest, message]) };
}

interface WireEvent {
  event: string;
  [key: string]: unknown;
}

/** A real wire `seq` moved past the turns before this run (`seqBase`); a
 *  token's `0` stays `0`, so it is still appended. */
function shiftSeq(data: unknown, base: number): unknown {
  if (base === 0 || !isWireEvent(data) || typeof data.seq !== 'number' || data.seq <= 0) {
    return data;
  }
  return { ...data, seq: data.seq + base };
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

/** Offered answers off an `awaiting_human` frame. Read from both the event's
 *  top level and its `payload` bag: `choices` is carried through the interrupt
 *  payload, and which of the two a given engine version surfaces it at is not
 *  worth coupling the widget to. Anything that is not a non-empty list of
 *  non-empty strings is treated as "no choices offered" — a malformed list
 *  must fall back to the free-text composer, never render dead buttons. */
function readChoices(data: WireEvent): string[] | undefined {
  const bag = data.payload;
  const raw =
    Array.isArray(data.choices)
      ? data.choices
      : typeof bag === 'object' && bag !== null && Array.isArray((bag as WireEvent).choices)
        ? ((bag as WireEvent).choices as unknown[])
        : null;
  if (!raw) return undefined;
  const choices = raw.filter((c): c is string => typeof c === 'string' && c.trim() !== '');
  return choices.length > 0 ? choices : undefined;
}

/** Add the `input` interrupt's question to the transcript as an assistant
 *  turn. Guarded against a replayed frame re-asking the same question. */
function appendPrompt(
  messages: WidgetChatMessage[],
  content: string,
  wireSeq: number,
): WidgetChatMessage[] {
  const last = messages[lastLiveIndex(messages)];
  if (last?.role === 'assistant' && last.content === content) return messages;
  return [
    ...messages,
    { id: nextId('assistant'), seq: nextSeq(messages, wireSeq), role: 'assistant', content },
  ];
}

/** Fold one already-JSON-parsed SSE `data:` payload into the chat state —
 *  issues-manual #5: sorted back into true wire order before returning, since
 *  an SSE reconnect/retry/replay can hand this one event's payload to the
 *  reducer out of the order the worker actually produced it in. */
export function applyWidgetEvent(
  state: WidgetChatState,
  data: unknown,
  transparency: WidgetTransparency = 'minimal',
): WidgetChatState {
  const next = applyWidgetEventUnsorted(state, shiftSeq(data, state.seqBase ?? 0), transparency);
  return next.messages === state.messages
    ? next
    : { ...next, messages: sortMessages(next.messages) };
}

/** T3.1's `act`-event label, built the way Studio's `ActBubble`
 *  (`packages/frontend/src/editor/chat/ChatBubbles.tsx`) actually presents an
 *  `act` today: the raw tool/teammate identifier, not a per-tool-name copy
 *  table — Studio has no such mapping to mirror, so this doesn't invent one
 *  either (see the widget T3.1 handover note). `delegate` gets the same "→"
 *  framing ActBubble uses; `tool` gets a present-tense verb around the raw
 *  target so it reads as a status line rather than a bare identifier. */
function describeAct(data: WireEvent): WidgetStep {
  const target = str(data.target);
  if (str(data.act_type) === 'delegate') {
    return { label: target ? `→ ${target}` : 'Handing off to a teammate' };
  }
  return { label: target ? `Using ${target}` : 'Using a tool' };
}

/** T3.2: only these two `guardrail` actions are worth surfacing to the
 *  visitor — `01-revised-analysis.md`'s point that async `policy_compliance`
 *  otherwise reaches them silently, after the fact. Every other guardrail
 *  decision (e.g. a simple `allow`) is invisible by design. */
const NOTICEABLE_GUARDRAIL_ACTIONS = new Set(['retract-and-regenerate', 'flag']);

function applyWidgetEventUnsorted(
  state: WidgetChatState,
  data: unknown,
  transparency: WidgetTransparency,
): WidgetChatState {
  if (!isWireEvent(data)) return state;
  switch (data.event) {
    case 'message_status':
      // B6: the running turn took a queued message as its reply.
      return data.status === 'delivered' ? unqueueMessage(state, str(data.message_id)) : state;
    case 'token':
      return {
        ...state,
        status: 'running',
        interrupt: null,
        step: null,
        messages: appendToken(state.messages, str(data.delta)),
      };
    case 'step_complete':
      return { ...state, interrupt: null, step: null, messages: finalizeStream(state.messages) };
    case 'think':
      // T3.1: never surfaces the model's own reasoning text (`summary`) —
      // that's chain-of-thought, not visitor-facing copy — just that
      // thinking is happening.
      return transparency === 'grounded' ? { ...state, step: { label: 'Thinking…' } } : state;
    case 'act':
      return transparency === 'grounded' ? { ...state, step: describeAct(data) } : state;
    case 'observe':
      return transparency === 'grounded' && state.step !== null
        ? { ...state, step: null }
        : state;
    case 'guardrail':
      return transparency === 'grounded' && NOTICEABLE_GUARDRAIL_ACTIONS.has(str(data.action))
        ? { ...state, notice: 'This answer was reviewed and corrected.' }
        : state;
    case 'awaiting_human': {
      // Branch on the interrupt kind (§6.8): the two are the same wire frame
      // but not the same situation, and collapsing them — as this reducer used
      // to — left the visitor staring at a typing indicator either way, unable
      // to tell "we're asking you something" from "someone on our team is
      // reviewing this".
      const messages = finalizeStream(state.messages);
      if (str(data.kind) === 'approval') {
        // No prompt text: it describes the parked tool call, which is operator
        // detail, not visitor detail. The banner says a review is happening.
        return {
          ...state,
          status: 'awaiting',
          messages,
          step: null,
          interrupt: { kind: 'approval', prompt: '' },
        };
      }
      const prompt = str(data.prompt);
      const choices = readChoices(data);
      const interrupt: WidgetInterrupt = { kind: 'input', prompt };
      if (choices) interrupt.choices = choices;
      return {
        ...state,
        status: 'awaiting',
        interrupt,
        step: null,
        messages: prompt ? appendPrompt(messages, prompt, num(data.seq)) : messages,
      };
    }
    case 'human_message': {
      // Replay after a reload re-delivers the visitor's own turn; skip it when
      // it just duplicates the message we already added optimistically.
      const content = str(data.content);
      const last = state.messages[lastLiveIndex(state.messages)];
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
      const status = str(data.status);
      // A cancelled run is a stop the visitor asked for, not a fault. Reporting
      // it as "the assistant could not complete this request" would blame the
      // product for doing exactly what they pressed.
      const failed = TERMINAL.has(status) && status !== 'succeeded' && status !== 'cancelled';
      return {
        ...state,
        status: failed ? 'error' : 'done',
        error: failed ? 'The assistant could not complete this request.' : state.error,
        interrupt: null,
        step: null,
        messages: finalizeStream(state.messages),
      };
    }
    case 'citations':
      return { ...state, messages: attachCitations(state.messages, parseCitations(data.citations)) };
    case 'run_failed':
      return {
        ...state,
        status: 'error',
        error: str(data.message) || 'Something went wrong. Please try again.',
        interrupt: null,
        step: null,
        messages: finalizeStream(state.messages),
      };
    default:
      // usage — not shown to the visitor.
      return state;
  }
}
