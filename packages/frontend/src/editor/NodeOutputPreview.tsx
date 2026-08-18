/**
 * T1.5 — what this step produced, inside the panel you configured it in.
 *
 * The gap: the only place a step's output existed was `OutputDrawer`, a strip
 * over the canvas foot that appears after a test run. So the loop "fill in a
 * field → run → look at what came out → fix the field" crossed the whole
 * screen twice, and on a tablet the drawer covered the canvas it was anchored
 * to. n8n solves this by putting output beside the parameters; Zapier gives
 * testing its own tab. The panel is docked and tabbed here (the phase-1
 * decision), so the output belongs on the Test tab — one tap from the fields,
 * and never covering them.
 *
 * Two views of one answer, as everywhere else in this editor: **Items**,
 * because the first question about what came out is "what is in it", and
 * **JSON**, because the second is "what exactly". Items used to be a grid —
 * one column per key anyone emitted, under the tab name *Table* — with a field
 * list standing in whenever there happened to be exactly one item.
 * `ItemRecords` is that field list for every item, so the answer no longer
 * changes shape with the number of answers; see that file for the argument.
 * The tab is named for the data rather than for its shape, which also keeps it
 * out of the way of the *Fields | JSON* toggle the Set-Fields editor puts a few
 * hundred pixels above it in the same panel. Pinned data
 * (P3.4) wins over a run: it is what later runs will actually use, and showing
 * the run's items while a pin overrides them would be a lie about what the
 * next run sees.
 */

import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';

import { getNodeOutput } from '../lib/flows';
import { cn } from '../lib/utils';
import { ItemRecords } from './rundrawer/ItemRecords';
import type { NodeRunState } from './run';
import type { PinnedItem } from './types';

/** Enough rows to see the shape and the spread; past that the JSON view is the
 *  honest surface. A table of 500 rows in a 640px panel is not a preview. */
const MAX_ROWS = 25;

export interface NodeOutputPreviewProps {
  nodeId: string;
  /** The last test run, when there is one. */
  runId?: string;
  state?: NodeRunState;
  /** Draft pinned items for this step (P3.4) — the preferred source. */
  pinnedItems?: PinnedItem[];
}

export function NodeOutputPreview({ nodeId, runId, state, pinnedItems }: NodeOutputPreviewProps) {
  const [view, setView] = useState<'items' | 'json'>('items');
  const status = state?.status ?? 'idle';
  const pinned = (pinnedItems?.length ?? 0) > 0;

  const output = useQuery({
    queryKey: ['node-output', runId, nodeId],
    queryFn: () => getNodeOutput(runId!, nodeId),
    // A pin makes the fetch pointless — the pinned items are what runs use.
    enabled: Boolean(runId) && !pinned && (status === 'succeeded' || status === 'failed'),
  });

  const items: PinnedItem[] = pinned
    ? pinnedItems!
    : ((output.data?.ports.main ?? []) as PinnedItem[]);

  return (
    <section className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-[650] text-ink-2">
          What this step produced
          {pinned && (
            <span className="ml-2 rounded-full bg-brand-soft px-1.5 py-px text-xs font-semibold text-brand-ink">
              Pinned
            </span>
          )}
        </h3>
        {items.length > 0 && (
          <div className="flex items-center gap-1" role="group" aria-label="Output view">
            <ViewTab active={view === 'items'} onClick={() => setView('items')}>
              Items
            </ViewTab>
            <ViewTab active={view === 'json'} onClick={() => setView('json')}>
              JSON
            </ViewTab>
          </div>
        )}
      </div>

      {status === 'running' && <p className="text-sm text-ink-3">Waiting for this step to finish…</p>}
      {!pinned && status === 'idle' && (
        <p className="text-sm text-ink-3">
          Run this step to see what it produces — the fields it emits are what later steps can
          use.
        </p>
      )}
      {output.isLoading && status !== 'running' && !pinned && (
        <p className="text-sm text-ink-3">Loading this step’s output…</p>
      )}
      {output.isError && !pinned && (
        <p className="text-sm text-danger-ink">Couldn’t load this step’s output.</p>
      )}
      {(pinned || output.data) && items.length === 0 && (
        <p className="text-sm text-ink-3">This step produced no items.</p>
      )}

      {items.length > 0 &&
        (view === 'items' ? (
          <ItemRecords
            items={items}
            max={MAX_ROWS}
            label="This step’s output items"
            footerHint="the JSON view has them all"
          />
        ) : (
          <pre className="max-h-[420px] overflow-auto rounded-btn bg-surface-2 p-2 font-mono text-xs leading-relaxed text-ink">
            {JSON.stringify(
              items.map((item) => item.json),
              null,
              2,
            )}
          </pre>
        ))}

      {/* The "showing 25 of N" line lives in `ItemRecords` with the records
          themselves — one renderer owns both what it drew and the count it
          stopped at. */}
    </section>
  );
}

function ViewTab({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={cn(
        'touch-target rounded-sm border px-2 py-1 text-sm font-semibold transition-colors',
        active
          ? 'border-brand-soft-2 bg-brand-soft text-brand-ink'
          : 'border-transparent text-ink-3 hover:bg-surface-2',
      )}
    >
      {children}
    </button>
  );
}
