/**
 * Shared §17.4 SSE follower (P4.6). Tails `GET /api/runs/{id}/stream` and
 * dispatches parsed payloads. `Last-Event-ID` resume uses the stream entry
 * `id:` the browser tracks on reconnect; an explicit `after` query param
 * supports manual resume when opening a fresh `EventSource`.
 */

import { useEffect, useRef } from 'react';

import { runStreamUrl } from '../lib/flows';
import { TERMINAL_RUN_STATUSES } from '../editor/run';

/** Lifecycle + chat events the editor consumes (§17.4 + §6.10). */
export const RUN_STREAM_EVENTS = [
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
  // §20.3 composer turns. Additive: every other consumer simply never sees
  // these names, because only the composer stream emits them.
  'flow_edit',
  'composer_done',
] as const;

export type RunStreamEventName = (typeof RUN_STREAM_EVENTS)[number];

export interface UseRunStreamOptions {
  /** Called with each parsed `data:` payload (already JSON-parsed). */
  onEvent: (data: unknown) => void;
  /** Fires once when a terminal `run_complete` / `run_failed` arrives. */
  onTerminal?: () => void;
  /**
   * The connection dropped or never opened. `EventSource` reconnects on its
   * own, so this is advisory — a consumer that has a polling fallback (the run
   * detail does) uses it to stop depending on the stream (OB-T5).
   */
  onError?: () => void;
  /** Resume from a prior stream entry id (`?after=`). */
  after?: string | null;
  /** When false, any open connection is closed. Default true. */
  enabled?: boolean;
  /**
   * Follow this URL instead of `runStreamUrl(runId)`. §20.3 composer turns are
   * not runs (D-CO5) and so live under `/api/flows/…/composer/turns/…/stream`,
   * but the frames are the same §17.4 shape — only the address differs. The
   * `runId` argument then names the *turn*, which is what keys the effect.
   */
  streamUrl?: string;
}

export function useRunStream(runId: string | null, options: UseRunStreamOptions): void {
  const { onEvent, onTerminal, onError, after, enabled = true, streamUrl } = options;
  const onEventRef = useRef(onEvent);
  const onTerminalRef = useRef(onTerminal);
  const onErrorRef = useRef(onError);
  onEventRef.current = onEvent;
  onTerminalRef.current = onTerminal;
  onErrorRef.current = onError;

  useEffect(() => {
    if (!runId || !enabled) return;

    const source = new EventSource(streamUrl ?? runStreamUrl(runId, after ?? undefined));
    source.onerror = () => {
      onErrorRef.current?.();
    };

    const handle = (event: MessageEvent<string>) => {
      let data: unknown;
      try {
        data = JSON.parse(event.data);
      } catch {
        return;
      }
      onEventRef.current(data);
      if (
        typeof data === 'object' &&
        data !== null &&
        'event' in data &&
        (data as { event: string }).event === 'run_complete'
      ) {
        const status = (data as { status?: string }).status;
        if (status && TERMINAL_RUN_STATUSES.has(status)) {
          onTerminalRef.current?.();
          source.close();
        }
      }
      if (
        typeof data === 'object' &&
        data !== null &&
        'event' in data &&
        (data as { event: string }).event === 'run_failed'
      ) {
        onTerminalRef.current?.();
        source.close();
      }
    };

    for (const name of RUN_STREAM_EVENTS) {
      source.addEventListener(name, handle);
    }

    return () => {
      source.close();
    };
  }, [runId, after, enabled, streamUrl]);
}
