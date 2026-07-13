// The run-stream follower (P8.2): tails `GET /v1/widgets/{id}/stream` over an
// `EventSource` and hands each parsed §17.4 payload to a callback. On a dropped
// connection `EventSource` reconnects on its own and re-sends the last `id:` as
// the `Last-Event-ID` header, which the server replays from — so re-attach is
// native and we only close explicitly on a terminal event (otherwise the
// browser would loop, reconnecting to a finished stream).

/** Every §17.4 event name that rides the stream, so each is dispatched (SSE
 * `event:`-named frames only fire listeners registered for that name). */
const STREAM_EVENTS = [
  'token',
  'step_start',
  'step_complete',
  'run_complete',
  'run_failed',
  'think',
  'act',
  'observe',
  'awaiting_human',
  'human_message',
  'guardrail',
  'usage',
] as const;

export interface RunFollower {
  close(): void;
}

export interface FollowRunOptions {
  /** Called with each parsed `data:` payload (already JSON-parsed). */
  onEvent: (data: unknown) => void;
  /** Fires once when a terminal `run_complete` / `run_failed` arrives. */
  onTerminal?: () => void;
}

export function followRun(url: string, options: FollowRunOptions): RunFollower {
  const source = new EventSource(url);
  let closed = false;
  const close = (): void => {
    if (closed) return;
    closed = true;
    source.close();
  };

  const handle = (event: MessageEvent<string>): void => {
    let data: unknown;
    try {
      data = JSON.parse(event.data);
    } catch {
      return;
    }
    options.onEvent(data);
    const name = typeof data === 'object' && data !== null ? (data as { event?: string }).event : undefined;
    if (name === 'run_complete' || name === 'run_failed') {
      options.onTerminal?.();
      close();
    }
  };

  for (const name of STREAM_EVENTS) {
    source.addEventListener(name, handle as EventListener);
  }

  return { close };
}
