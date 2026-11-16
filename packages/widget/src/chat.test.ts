import { describe, expect, it } from 'vitest';
import {
  appendUserMessage,
  applyWidgetEvent,
  followNextRun,
  initialChatState,
  resolveInterrupt,
  settleUserMessage,
  unqueueMessage,
} from './chat';

describe('applyWidgetEvent', () => {
  it('streams tokens into a single assistant message', () => {
    let state = initialChatState();
    state = appendUserMessage(state, 'hi');
    state = applyWidgetEvent(state, { event: 'token', delta: 'Hel' });
    state = applyWidgetEvent(state, { event: 'token', delta: 'lo' });
    const assistant = state.messages[state.messages.length - 1];
    expect(assistant.role).toBe('assistant');
    expect(assistant.content).toBe('Hello');
    expect(assistant.streaming).toBe(true);
    expect(state.status).toBe('running');
  });

  it('finalizes the streaming bubble on step_complete', () => {
    let state = applyWidgetEvent(initialChatState(), { event: 'token', delta: 'Hi' });
    state = applyWidgetEvent(state, { event: 'step_complete', status: 'succeeded' });
    expect(state.messages[state.messages.length - 1].streaming).toBe(false);
  });

  it('marks the run done on a succeeded run_complete', () => {
    let state = applyWidgetEvent(initialChatState(), { event: 'token', delta: 'Hi' });
    state = applyWidgetEvent(state, { event: 'run_complete', status: 'succeeded' });
    expect(state.status).toBe('done');
    expect(state.messages[state.messages.length - 1].streaming).toBe(false);
  });

  it('surfaces an error on run_failed', () => {
    const state = applyWidgetEvent(initialChatState(), { event: 'run_failed', message: 'boom' });
    expect(state.status).toBe('error');
    expect(state.error).toBe('boom');
  });

  it('treats a non-succeeded run_complete as an error', () => {
    const state = applyWidgetEvent(initialChatState(), { event: 'run_complete', status: 'failed' });
    expect(state.status).toBe('error');
    expect(state.error).toBeTruthy();
  });

  it('waits (no composer lock) on awaiting_human', () => {
    const state = applyWidgetEvent(initialChatState(), {
      event: 'awaiting_human',
      kind: 'approval',
      prompt: 'ok?',
    });
    expect(state.status).toBe('awaiting');
  });

  it('treats a cancelled run as a stop, not a failure', () => {
    let state = applyWidgetEvent(initialChatState(), { event: 'token', delta: 'thinking' });
    state = applyWidgetEvent(state, { event: 'run_complete', status: 'cancelled' });
    expect(state.status).toBe('done');
    expect(state.error).toBeNull();
  });
});

describe('applyWidgetEvent — §6.8 interrupts', () => {
  const awaiting = (extra: Record<string, unknown>) => ({
    event: 'awaiting_human',
    prompt: 'Should I file this as urgent?',
    ...extra,
  });

  it('renders an input interrupt as a visible question, not a typing dot', () => {
    const state = applyWidgetEvent(initialChatState(), awaiting({ kind: 'input' }));
    expect(state.interrupt).toEqual({ kind: 'input', prompt: 'Should I file this as urgent?' });
    // The question is the visitor's to read, so it joins the transcript.
    expect(state.messages.at(-1)).toMatchObject({
      role: 'assistant',
      content: 'Should I file this as urgent?',
    });
  });

  it('reads choices off the event payload', () => {
    const state = applyWidgetEvent(
      initialChatState(),
      awaiting({ kind: 'input', payload: { choices: ['Yes', 'No'] } }),
    );
    expect(state.interrupt?.choices).toEqual(['Yes', 'No']);
  });

  it('falls back to free text rather than dead buttons on a malformed choice list', () => {
    for (const payload of [{ choices: [] }, { choices: ['', '  '] }, { choices: 'Yes' }]) {
      const state = applyWidgetEvent(initialChatState(), awaiting({ kind: 'input', payload }));
      expect(state.interrupt?.choices).toBeUndefined();
    }
  });

  it('withholds the prompt on an approval gate (SEC-F3: operator detail)', () => {
    const state = applyWidgetEvent(
      initialChatState(),
      awaiting({ kind: 'approval', prompt: 'call refund_customer(order=A-1, amount=500)' }),
    );
    expect(state.interrupt).toEqual({ kind: 'approval', prompt: '' });
    // And nothing about the parked tool call reaches the transcript either.
    expect(state.messages).toHaveLength(0);
  });

  it('does not re-ask a replayed question', () => {
    let state = applyWidgetEvent(initialChatState(), awaiting({ kind: 'input' }));
    state = applyWidgetEvent(state, awaiting({ kind: 'input' }));
    expect(state.messages.filter((m) => m.role === 'assistant')).toHaveLength(1);
  });

  it('clears the interrupt once the run moves again', () => {
    const parked = applyWidgetEvent(initialChatState(), awaiting({ kind: 'approval' }));
    expect(parked.interrupt).not.toBeNull();
    expect(applyWidgetEvent(parked, { event: 'token', delta: 'ok' }).interrupt).toBeNull();
    expect(
      applyWidgetEvent(parked, { event: 'run_complete', status: 'cancelled' }).interrupt,
    ).toBeNull();
    expect(applyWidgetEvent(parked, { event: 'run_failed', message: 'x' }).interrupt).toBeNull();
  });

  it('retires the buttons on the first pick only', () => {
    const state = applyWidgetEvent(
      initialChatState(),
      awaiting({ kind: 'input', payload: { choices: ['Yes', 'No'] } }),
    );
    const chosen = resolveInterrupt(state, 'Yes');
    expect(chosen.interrupt?.chosen).toBe('Yes');
    // A second tap cannot overwrite the first — it already sent.
    expect(resolveInterrupt(chosen, 'No').interrupt?.chosen).toBe('Yes');
    expect(resolveInterrupt(initialChatState(), 'Yes').interrupt).toBeNull();
  });

  it('dedupes a replayed human_message against the optimistic one', () => {
    let state = appendUserMessage(initialChatState(), 'refund please');
    state = applyWidgetEvent(state, { event: 'human_message', content: 'refund please' });
    expect(state.messages.filter((m) => m.role === 'user')).toHaveLength(1);
  });

  it('ignores builder-facing trace events', () => {
    const start = appendUserMessage(initialChatState(), 'hi');
    const after = applyWidgetEvent(start, { event: 'act', act_type: 'tool', target: 'search' });
    expect(after).toBe(start);
  });

  it('sorts by the wire seq, not arrival order, after an out-of-order frame (issues-manual #5)', () => {
    // §17.4's `seq` is assigned by the worker as each event is produced; SSE
    // can still hand the reducer two frames in the wrong order on a
    // reconnect/retry. `seq` 3 arrives here before `seq` 2 — the true order
    // was 1, 2, 3 — and plain array-append has no way to correct for that.
    let state = initialChatState();
    state = applyWidgetEvent(state, { event: 'human_message', content: 'first', seq: 1 });
    state = applyWidgetEvent(state, { event: 'human_message', content: 'third', seq: 3 });
    state = applyWidgetEvent(state, { event: 'human_message', content: 'second', seq: 2 });
    expect(state.messages.map((m) => m.content)).toEqual(['first', 'second', 'third']);
  });

  it('does not let a token bubble (always seq 0) sort ahead of everything else', () => {
    let state = initialChatState();
    state = applyWidgetEvent(state, { event: 'human_message', content: 'hi', seq: 1 });
    state = applyWidgetEvent(state, { event: 'token', delta: 'Hello' });
    expect(state.messages.map((m) => m.role)).toEqual(['user', 'assistant']);
    expect(state.messages[1].content).toBe('Hello');
  });
});

describe('applyWidgetEvent — Phase 3 "grounded" transparency (T3.1/T3.2)', () => {
  it('still ignores think/act/observe/guardrail at the default (minimal) tier', () => {
    // No third argument — every existing call site (and the 18 tests above)
    // must keep behaving exactly as before T3.4 added the tier.
    const start = appendUserMessage(initialChatState(), 'hi');
    let state = applyWidgetEvent(start, { event: 'think', iteration: 1, summary: 'reasoning' });
    expect(state).toBe(start);
    state = applyWidgetEvent(start, { event: 'act', act_type: 'tool', target: 'knowledge_search' });
    expect(state).toBe(start);
    state = applyWidgetEvent(start, { event: 'observe', iteration: 1, summary: 'result' });
    expect(state).toBe(start);
    state = applyWidgetEvent(start, {
      event: 'guardrail',
      rule: 'r1',
      action: 'retract-and-regenerate',
      detail: null,
    });
    expect(state).toBe(start);
  });

  it('surfaces a step on act/think at the grounded tier, never the raw reasoning text', () => {
    let state = applyWidgetEvent(
      initialChatState(),
      { event: 'think', iteration: 1, summary: 'I should check the knowledge base first' },
      'grounded',
    );
    expect(state.step).toEqual({ label: 'Thinking…' });
    expect(JSON.stringify(state.step)).not.toContain('knowledge base');

    state = applyWidgetEvent(
      state,
      { event: 'act', act_type: 'tool', target: 'knowledge_search' },
      'grounded',
    );
    expect(state.step).toEqual({ label: 'Using knowledge_search' });
  });

  it('labels a delegate act like ActBubble\'s own "→ target" framing', () => {
    const state = applyWidgetEvent(
      initialChatState(),
      { event: 'act', act_type: 'delegate', target: 'billing-specialist' },
      'grounded',
    );
    expect(state.step).toEqual({ label: '→ billing-specialist' });
  });

  it('clears the step on observe, step_complete, and a new token', () => {
    const stepped = applyWidgetEvent(
      initialChatState(),
      { event: 'act', act_type: 'tool', target: 'knowledge_search' },
      'grounded',
    );
    expect(stepped.step).not.toBeNull();

    expect(
      applyWidgetEvent(stepped, { event: 'observe', iteration: 1, summary: 'x' }, 'grounded').step,
    ).toBeNull();
    expect(
      applyWidgetEvent(stepped, { event: 'step_complete', status: 'succeeded' }, 'grounded').step,
    ).toBeNull();
    expect(applyWidgetEvent(stepped, { event: 'token', delta: 'Hi' }, 'grounded').step).toBeNull();
    expect(
      applyWidgetEvent(stepped, { event: 'run_complete', status: 'succeeded' }, 'grounded').step,
    ).toBeNull();
  });

  it('shows a guardrail notice only for retract-and-regenerate or flag, never for other actions', () => {
    const base = initialChatState();
    const retracted = applyWidgetEvent(
      base,
      { event: 'guardrail', rule: 'r1', action: 'retract-and-regenerate', detail: null },
      'grounded',
    );
    expect(retracted.notice).toBe('This answer was reviewed and corrected.');

    const flagged = applyWidgetEvent(
      base,
      { event: 'guardrail', rule: 'r1', action: 'flag', detail: null },
      'grounded',
    );
    expect(flagged.notice).toBe('This answer was reviewed and corrected.');

    const allowed = applyWidgetEvent(
      base,
      { event: 'guardrail', rule: 'r1', action: 'allow', detail: null },
      'grounded',
    );
    expect(allowed.notice).toBeNull();
    expect(allowed).toBe(base);
  });

  it('clears the guardrail notice once the visitor sends their next message', () => {
    const noticed = applyWidgetEvent(
      initialChatState(),
      { event: 'guardrail', rule: 'r1', action: 'flag', detail: null },
      'grounded',
    );
    expect(noticed.notice).not.toBeNull();
    expect(appendUserMessage(noticed, 'thanks').notice).toBeNull();
  });
});

describe('chat midturn message (B6)', () => {
  const contents = (state: ReturnType<typeof initialChatState>) =>
    state.messages.map((m) => `${m.role}:${m.content}${m.queued ? ' (queued)' : ''}`);

  it('sorts the next turn after the last one, though its wire seq restarts at 1', () => {
    let state = followNextRun(appendUserMessage(initialChatState(), 'Hello'));
    state = applyWidgetEvent(state, { event: 'human_message', content: 'Hello', seq: 1 });
    state = applyWidgetEvent(state, { event: 'token', delta: 'Hi there' });
    state = applyWidgetEvent(state, { event: 'run_complete', status: 'succeeded', seq: 2 });
    state = followNextRun(appendUserMessage(state, 'how things'));
    state = applyWidgetEvent(state, { event: 'human_message', content: 'how things', seq: 1 });
    state = applyWidgetEvent(state, { event: 'token', delta: 'Fine' });
    expect(contents(state)).toEqual([
      'user:Hello',
      'assistant:Hi there',
      'user:how things',
      'assistant:Fine',
    ]);
  });

  it('keeps a queued message below the reply still arriving', () => {
    let state = followNextRun(appendUserMessage(initialChatState(), 'refund me'));
    state = applyWidgetEvent(state, { event: 'token', delta: 'Looking' });
    state = settleUserMessage(appendUserMessage(state, 'ORD-42'), 'ORD-42', 'msg-2', true);
    state = applyWidgetEvent(state, { event: 'token', delta: ' it up', seq: 0 });
    state = applyWidgetEvent(state, { event: 'step_complete', seq: 5 });
    expect(contents(state)).toEqual([
      'user:refund me',
      'assistant:Looking it up',
      'user:ORD-42 (queued)',
    ]);
  });

  it('a delivered message_status takes it out of the queue, where the transcript is', () => {
    let state = followNextRun(appendUserMessage(initialChatState(), 'refund me'));
    state = settleUserMessage(appendUserMessage(state, 'ORD-42'), 'ORD-42', 'msg-2', true);
    state = applyWidgetEvent(state, {
      event: 'message_status',
      message_id: 'msg-2',
      status: 'delivered',
      seq: 3,
    });
    state = applyWidgetEvent(state, { event: 'token', delta: 'Refunded' });
    expect(contents(state)).toEqual(['user:refund me', 'user:ORD-42', 'assistant:Refunded']);
    expect(unqueueMessage(state, 'msg-2')).toBe(state);
  });
});
