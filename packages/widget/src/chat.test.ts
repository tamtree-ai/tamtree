import { describe, expect, it } from 'vitest';
import { appendUserMessage, applyWidgetEvent, initialChatState } from './chat';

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
