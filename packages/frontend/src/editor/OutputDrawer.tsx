/**
 * Per-node output (P2.6): status, duration, and the persisted §17.1 items
 * grouped by output port, fetched lazily from
 * `GET /api/runs/{id}/nodes/{id}/output`.
 *
 * It used to float over the canvas foot on its own. Since A1 it renders
 * **inside the run drawer** (`embedded`), because the run drawer is now the
 * editor's run surface and two of those — one floating over the other — is one
 * too many. The floating form is kept for nothing; the prop exists so the
 * change is a placement, not a rewrite, and so A4 can replace the body with the
 * tree and its detail pane without unpicking this component first.
 */

import { useQuery } from '@tanstack/react-query';

import { getNodeOutput } from '../lib/flows';
import { cn } from '../lib/utils';
import type { NodeRunState } from './run';
import type { PinnedItem } from './types';

const STATUS_CHIP: Record<string, string> = {
  succeeded: 'bg-good-soft text-good-ink',
  failed: 'bg-danger-soft text-danger-ink',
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
  /** Rendered inside the run drawer rather than floating over the canvas: no
   *  card of its own, and it scrolls within the room the drawer gives it. */
  embedded?: boolean;
}

export function OutputDrawer({
  runId,
  nodeId,
  state,
  pinned,
  onPin,
  onUnpin,
  embedded,
}: OutputDrawerProps) {
  const output = useQuery({
    queryKey: ['node-output', runId, nodeId],
    queryFn: () => getNodeOutput(runId, nodeId),
    enabled: state.status === 'succeeded' || state.status === 'failed',
  });

  /* `?? {}`, not `data.ports`: a response without a `ports` object — an older
     run's doc, a shape that drifted, a proxy returning something else with a
     200 — used to throw out of `Object.entries` and unmount this component.
     That was survivable while it floated over the canvas; now that it renders
     inside the run drawer it would take the whole run surface with it, which is
     a hard failure for a soft problem. An empty port list falls through to the
     "produced no output items" line below, which is the honest thing to say
     when there is nothing to show. */
  const ports = Object.entries(output.data?.ports ?? {});
  const mainItems = (output.data?.ports?.main ?? []) as PinnedItem[];
  return (
    <div
      className={cn(
        embedded
          ? 'h-full overflow-y-auto px-3 pb-3 pt-1'
          : 'absolute inset-x-3 bottom-3 z-10 max-h-[45%] overflow-y-auto rounded border border-line bg-surface p-3 shadow-pop',
      )}
    >
      <div className="flex items-center gap-2">
        <span className="font-mono text-sm text-ink-2">{nodeId}</span>
        <span
          className={cn(
            'rounded-full px-2 py-0.5 text-xs font-semibold',
            STATUS_CHIP[state.status] ?? 'bg-neutral-soft text-ink-2',
          )}
        >
          {state.status === 'running' ? 'Running…' : state.status}
        </span>
        {state.durationMs != null && (
          <span className="text-sm text-ink-3">{state.durationMs} ms</span>
        )}
        <span className="ml-auto" />
        {pinned && onUnpin && (
          <button
            type="button"
            onClick={onUnpin}
            className="rounded-full bg-brand-soft-2 px-2 py-0.5 text-xs font-semibold text-brand-ink hover:opacity-80"
          >
            📌 Unpin output
          </button>
        )}
        {!pinned && onPin && mainItems.length > 0 && (
          <button
            type="button"
            onClick={() => onPin(mainItems)}
            title="Keep this output as test data: later test runs reuse it instead of running the step"
            className="rounded-full border border-line-2 px-2 py-0.5 text-xs font-semibold text-ink-2 hover:bg-surface-2"
          >
            📌 Pin output
          </button>
        )}
      </div>

      {state.status === 'running' && (
        <p className="mt-2 text-sm text-ink-3">Waiting for this step to finish…</p>
      )}
      {output.isLoading && state.status !== 'running' && (
        <p className="mt-2 text-sm text-ink-3">Loading output…</p>
      )}
      {output.isError && (
        <p className="mt-2 text-sm text-danger-ink">Couldn’t load this step’s output.</p>
      )}
      {output.data && ports.length === 0 && (
        <p className="mt-2 text-sm text-ink-3">This step produced no output items.</p>
      )}

      {ports.map(([port, items]) => (
        <div key={port} className="mt-2">
          <p className="text-sm font-semibold text-ink-2">
            {port} → {items.length} item{items.length === 1 ? '' : 's'}
          </p>
          <pre className="mt-1 overflow-x-auto rounded bg-surface-2 p-2 font-mono text-xs leading-relaxed text-ink">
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
