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
 * Two views of one answer, as everywhere else in this editor: a **table**,
 * because the first question about a list of items is "how many, and what
 * fields", and **JSON**, because the second is "what exactly". Pinned data
 * (P3.4) wins over a run: it is what later runs will actually use, and showing
 * the run's items while a pin overrides them would be a lie about what the
 * next run sees.
 */

import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';

import { Badge, Table, TableFrame, Td, Th, Tr } from '../components/ui';
import { getNodeOutput } from '../lib/flows';
import { cn } from '../lib/utils';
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
  const [view, setView] = useState<'table' | 'json'>('table');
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
            <ViewTab active={view === 'table'} onClick={() => setView('table')}>
              Table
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
        (view === 'table' ? (
          // A single record reads as a list of its fields — the "how many,
          // what fields" question a table answers has only one answer to
          // give. A table earns its keep once there is more than one row to
          // compare.
          items.length === 1 ? (
            <OutputFieldList item={items[0]} />
          ) : (
            <OutputTable items={items} />
          )
        ) : (
          <pre className="max-h-[420px] overflow-auto rounded-btn bg-surface-2 p-2 font-mono text-xs leading-relaxed text-ink">
            {JSON.stringify(
              items.map((item) => item.json),
              null,
              2,
            )}
          </pre>
        ))}

      {items.length > MAX_ROWS && view === 'table' && (
        <p className="text-sm text-ink-3">
          Showing the first {MAX_ROWS} of {items.length} items — the JSON view has them all.
        </p>
      )}
    </section>
  );
}

/** The items as a grid: one column per field anyone emitted, one row per item.
 *  Columns come from the union rather than the first item's keys — a run where
 *  item 2 carries a field item 1 does not is exactly the case worth seeing. */
function OutputTable({ items }: { items: PinnedItem[] }) {
  const shown = items.slice(0, MAX_ROWS);
  const columns: string[] = [];
  for (const item of shown) {
    for (const key of Object.keys(item.json ?? {})) {
      if (!columns.includes(key)) columns.push(key);
    }
  }
  if (columns.length === 0) {
    return <p className="text-sm text-ink-3">The items have no fields on them.</p>;
  }
  // The shared table primitives, not hand-rolled markup: this is the same
  // "rows of records" the run pages render, and a second table style inside
  // the editor is how two of them end up 4px apart.
  return (
    <TableFrame label="This step’s output items">
      <Table>
        <thead>
          <Tr>
            {columns.map((column) => (
              <Th key={column}>{column}</Th>
            ))}
          </Tr>
        </thead>
        <tbody>
          {shown.map((item, index) => (
            <Tr key={index}>
              {columns.map((column) => (
                <Td key={column} className="max-w-[240px] truncate font-mono text-xs">
                  {cellText((item.json ?? {})[column])}
                </Td>
              ))}
            </Tr>
          ))}
        </tbody>
      </Table>
    </TableFrame>
  );
}

/** A single record as a readable field list — name, type, value — rather than
 *  a one-row table whose columns run off the panel's width. The same
 *  `divide-y` list `ParamTable` uses for a tool's schema, applied to values
 *  instead of descriptions. */
function OutputFieldList({ item }: { item: PinnedItem }) {
  const fields = Object.entries(item.json ?? {});
  if (fields.length === 0) {
    return <p className="text-sm text-ink-3">This item has no fields on it.</p>;
  }
  return (
    <ul className="divide-y divide-line rounded-btn border border-line">
      {fields.map(([key, value]) => (
        <li key={key} className="flex flex-col gap-1 px-3 py-2.5">
          <div className="flex items-center gap-2">
            <code className="font-mono text-sm text-ink">{key}</code>
            <Badge tone="neutral">{fieldType(value)}</Badge>
          </div>
          <FieldValue value={value} />
        </li>
      ))}
    </ul>
  );
}

/** The JSON-schema-flavoured type word for a value — the same vocabulary the
 *  contract fields and pill mismatch hints already use. */
function fieldType(value: unknown): string {
  if (value === null) return 'null';
  if (Array.isArray(value)) return 'array';
  return typeof value;
}

/** Long text past this length collapses behind "Expand" — a system prompt or
 *  a document body is a paragraph, not a value to scan inline. */
const LONG_TEXT_THRESHOLD = 240;

function FieldValue({ value }: { value: unknown }) {
  const [expanded, setExpanded] = useState(false);

  if (value === undefined) return <span className="text-sm text-ink-3 italic">empty</span>;
  if (value === null) return <span className="font-mono text-sm text-brand">null</span>;
  if (typeof value === 'boolean') {
    return (
      <span className={cn('font-mono text-sm font-semibold', value ? 'text-good-ink' : 'text-ink-3')}>
        {String(value)}
      </span>
    );
  }
  if (typeof value === 'number') {
    return <span className="font-mono text-sm text-brand-ink">{value}</span>;
  }
  if (typeof value === 'string') {
    const long = value.length > LONG_TEXT_THRESHOLD;
    return (
      <div className="flex flex-col items-start gap-1">
        <span
          className={cn(
            'font-mono text-sm break-all text-ink',
            long && !expanded && 'line-clamp-2',
          )}
        >
          {value}
        </span>
        {long && (
          <button
            type="button"
            className="text-xs font-semibold text-brand-ink hover:underline"
            onClick={() => setExpanded((e) => !e)}
          >
            {expanded ? 'Collapse' : 'Expand'}
          </button>
        )}
      </div>
    );
  }
  // Object or array: nested JSON, not a nested list — a second field-list
  // recursion for the rare deeply-nested output isn't worth the depth it adds
  // to a preview whose job is "what shape came out", not "browse it here".
  return (
    <pre className="max-h-[160px] w-full overflow-auto rounded-sm bg-surface-2 px-2 py-1.5 font-mono text-xs leading-relaxed text-ink">
      {JSON.stringify(value, null, 2)}
    </pre>
  );
}

/** One cell. A missing field renders as an em dash rather than as empty space:
 *  "this item does not have it" and "it is the empty string" are different
 *  answers, and the difference is usually the bug. */
function cellText(value: unknown): string {
  if (value === undefined) return '—';
  if (value === null) return 'null';
  if (typeof value === 'string') return value;
  return JSON.stringify(value);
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
