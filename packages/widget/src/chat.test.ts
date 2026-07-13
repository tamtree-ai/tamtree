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
});
