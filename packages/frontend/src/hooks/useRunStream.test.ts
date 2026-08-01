import { renderHook } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { RUN_STREAM_EVENTS, useRunStream } from './useRunStream';

class FakeEventSource {
  static instances: FakeEventSource[] = [];
  url: string;
  listeners = new Map<string, (event: MessageEvent<string>) => void>();

  constructor(url: string) {
    this.url = url;
    FakeEventSource.instances.push(this);
  }

  addEventListener(type: string, handler: (event: MessageEvent<string>) => void) {
    this.listeners.set(type, handler);
  }

  close() {
    /* noop */
  }

  emit(type: string, data: unknown) {
    const handler = this.listeners.get(type);
    if (!handler) return;
    handler({ data: JSON.stringify(data) } as MessageEvent<string>);
  }
}

afterEach(() => {
  vi.unstubAllGlobals();
  FakeEventSource.instances = [];
});

describe('useRunStream', () => {
  it('subscribes to every lifecycle and chat event name', () => {
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    const onEvent = vi.fn();

    renderHook(() => useRunStream('run-42', { onEvent }));

    const source = FakeEventSource.instances[0];
    expect(source.url).toBe('/api/runs/run-42/stream');
    for (const name of RUN_STREAM_EVENTS) {
      expect(source.listeners.has(name)).toBe(true);
    }
  });

  it('resumes with ?after= when provided', () => {
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    renderHook(() => useRunStream('run-42', { onEvent: vi.fn(), after: '1700000000000-0' }));
    expect(FakeEventSource.instances[0].url).toBe(
      '/api/runs/run-42/stream?after=1700000000000-0',
    );
  });

  it('dispatches parsed payloads and closes on terminal events', () => {
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    const onEvent = vi.fn();
    const onTerminal = vi.fn();
    const close = vi.spyOn(FakeEventSource.prototype, 'close');

    renderHook(() => useRunStream('run-42', { onEvent, onTerminal }));

    const source = FakeEventSource.instances[0];
    source.emit('step_start', { event: 'step_start', step_id: 'greet' });
    expect(onEvent).toHaveBeenCalledWith({ event: 'step_start', step_id: 'greet' });

    source.emit('run_complete', { event: 'run_complete', status: 'succeeded' });
    expect(onTerminal).toHaveBeenCalled();
    expect(close).toHaveBeenCalled();
  });

  it('follows `streamUrl` instead of the run route when given one (§20.3)', () => {
    vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
    const onEvent = vi.fn();
    const streamUrl = '/api/flows/flow-1/composer/turns/turn-9/stream';

    // The id argument names the *turn* here: a composer turn is not a run, so
    // there is no `/api/runs/…` resource to fall back to.
    renderHook(() => useRunStream('turn-9', { onEvent, streamUrl }));

    const source = FakeEventSource.instances[0];
    expect(source.url).toBe(streamUrl);
    expect(source.listeners.has('flow_edit')).toBe(true);
    expect(source.listeners.has('composer_done')).toBe(true);
  });
});
