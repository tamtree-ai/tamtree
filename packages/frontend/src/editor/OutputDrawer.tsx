/**
 * Per-node output drawer (P2.6): after a test run, selecting a node that
 * produced output slides this over the canvas foot — status, duration, and
 * the persisted §17.1 items grouped by output port, fetched lazily from
 * `GET /api/runs/{id}/nodes/{id}/output`.
 */

import { useQuery } from '@tanstack/react-query';

import { getNodeOutput } from '../lib/flows';
import { cn } from '../lib/utils';
import type { NodeRunState } from './run';
import type { PinnedItem } from './types';

const STATUS_CHIP: Record<string, string> = {
  succeeded: 'bg-good-soft text-good-ink',
  failed: 'bg-critical-soft text-critical-ink',
  running: 'bg-running-soft text-running-ink',
};

export interface OutputDrawerProps {
  runId: string;
  nodeId: string;
  state: NodeRunState;
  /** This step's output is currently pinned on the draft (P3.4). */
  pinned?: boolean;
  /** Pin the step's `main` items so later test runs reuse them (P3.4). */
  onPin?: (items: PinnedItem[]) => void;
  onUnpin?: () => void;
}

export function OutputDrawer({ runId, nodeId, state, pinned, onPin, onUnpin }: OutputDrawerProps) {
  const output = useQuery({
    queryKey: ['node-output', runId, nodeId],
    queryFn: () => getNodeOutput(runId, nodeId),
    enabled: state.status === 'succeeded' || state.status === 'failed',
  });

  const ports = output.data ? Object.entries(output.data.ports) : [];
  const mainItems = (output.data?.ports.main ?? []) as PinnedItem[];
  return (
    <div className="absolute inset-x-3 bottom-3 z-10 max-h-[45%] overflow-y-auto rounded border border-hairline bg-surface p-3 shadow-card-lg">
      <div className="flex items-center gap-2">
        <span className="font-mono text-[12px] text-ink-2">{nodeId}</span>
        <span
          className={cn(
            'rounded-full px-2 py-0.5 text-[11.5px] font-semibold',
            STATUS_CHIP[state.status] ?? 'bg-neutral-soft text-ink-2',
          )}
        >
          {state.status === 'running' ? 'Running…' : state.status}
        </span>
        {state.durationMs != null && (
          <span className="text-[12px] text-ink-3">{state.durationMs} ms</span>
        )}
        <span className="ml-auto" />
        {pinned && onUnpin && (
          <button
            type="button"
            onClick={onUnpin}
            className="rounded-full bg-brand-soft-2 px-2 py-0.5 text-[11.5px] font-semibold text-brand-ink hover:opacity-80"
          >
            📌 Unpin output
          </button>
        )}
        {!pinned && onPin && mainItems.length > 0 && (
          <button
            type="button"
            onClick={() => onPin(mainItems)}
            title="Keep this output as test data: later test runs reuse it instead of running the step"
            className="rounded-full border border-hairline-2 px-2 py-0.5 text-[11.5px] font-semibold text-ink-2 hover:bg-surface-2"
          >
            📌 Pin output
          </button>
        )}
      </div>

      {state.status === 'running' && (
        <p className="mt-2 text-[12.5px] text-ink-3">Waiting for this step to finish…</p>
      )}
      {output.isLoading && state.status !== 'running' && (
        <p className="mt-2 text-[12.5px] text-ink-3">Loading output…</p>
      )}
      {output.isError && (
        <p className="mt-2 text-[12.5px] text-critical-ink">Couldn’t load this step’s output.</p>
      )}
      {output.data && ports.length === 0 && (
        <p className="mt-2 text-[12.5px] text-ink-3">This step produced no output items.</p>
      )}

      {ports.map(([port, items]) => (
        <div key={port} className="mt-2">
          <p className="text-[12px] font-semibold text-ink-2">
            {port} → {items.length} item{items.length === 1 ? '' : 's'}
          </p>
          <pre className="mt-1 overflow-x-auto rounded bg-surface-2 p-2 font-mono text-[11.5px] leading-relaxed text-ink">
            {JSON.stringify(
              items.map((item) => item.json),
              null,
              2,
            )}
          </pre>
        </div>
      ))}
    </div>
  );
}
