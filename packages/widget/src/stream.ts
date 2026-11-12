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
  // knowledge-plugins E2: the sources behind an answer, after its tokens.
  'citations',
  // Chat midturn message B6: a queued message's outcome.
  'message_status',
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

/** How many times in a row a stream is reopened with a fresh ticket before the
 * follower gives up (each reopen that delivers an event resets the count). */
const MAX_REOPENS = 3;

/** Follow a run. `openUrl` returns the stream URL to connect to — a fresh one
 * each call, because the stream ticket in it is single-use (L4). The browser's
 * own reconnect re-sends the spent ticket and is refused, which closes the
 * source; the follower then reopens with a new ticket, resuming after the last
 * event it saw. */
export function followRun(
  openUrl: (after: string | null) => Promise<string>,
  options: FollowRunOptions,
): RunFollower {
  let source: EventSource | null = null;
  let closed = false;
  let lastEventId: string | null = null;
  let reopens = 0;
  const close = (): void => {
    if (closed) return;
    closed = true;
    source?.close();
  };

  const handle = (event: MessageEvent<string>): void => {
    reopens = 0;
    if (event.lastEventId) lastEventId = event.lastEventId;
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

  const open = async (): Promise<void> => {
    let url: string;
    try {
      url = await openUrl(lastEventId);
    } catch {
      return; // no ticket, no stream: the send path already reported the failure
    }
    if (closed) return;
    const current = new EventSource(url);
    source = current;
    for (const name of STREAM_EVENTS) {
      current.addEventListener(name, handle as EventListener);
    }
    current.addEventListener('error', () => {
      // CONNECTING means the browser is retrying on its own; CLOSED means it
      // gave up (here, almost always: the spent ticket was refused).
      if (closed || current.readyState !== EventSource.CLOSED) return;
      if (reopens >= MAX_REOPENS) return;
      reopens += 1;
      void open();
    });
  };

  void open();
  return { close };
}
