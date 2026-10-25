/**
 * Workbench UX (WB-2): items as a table — one row per item, one column per
 * field anyone emitted. The Output pane's third view beside Records and JSON:
 * Records answers "what is in this item", the table answers "how do these
 * items compare", which is what a step that returns twenty rows from a sheet
 * is asked. Columns are `ItemRecords`' union, so the two views never disagree
 * about which fields exist; a missing field is `—`, a present null `null`.
 */

import { unionColumns } from '../../components/runs/runtree/ItemRecords';
import type { PinnedItem } from '../types';

/** Rows past this go to the run page; a drawer table is a glance. */
const ROWS_MAX = 100;

function cellText(value: unknown): string {
  if (value === null) return 'null';
  if (typeof value === 'string') return value;
  if (typeof value === 'number' || typeof value === 'boolean') return String(value);
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

export function ItemTable({ items, label }: { items: readonly PinnedItem[]; label: string }) {
  const columns = unionColumns(items);
  const rows = items.slice(0, ROWS_MAX);
  return (
    <div className="overflow-auto rounded-btn border border-line-2 bg-surface" data-testid="item-table">
      <table className="w-full border-collapse text-xs" aria-label={label}>
        <thead className="sticky top-0 bg-surface-2">
          <tr>
            <th className="px-2 py-1.5 text-right font-[650] text-ink-3">#</th>
            {columns.map((column) => (
              <th key={column} className="whitespace-nowrap px-2 py-1.5 text-left font-mono font-[650] text-ink-2">
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((item, index) => (
            <tr key={index} className="border-t border-line hover:bg-surface-2">
              <td className="px-2 py-1.5 text-right tabular-nums text-ink-3">{index + 1}</td>
              {columns.map((column) => {
                const has = item.json && column in item.json;
                const text = has ? cellText(item.json[column]) : '—';
                return (
                  <td
                    key={column}
                    title={has ? text : 'Not on this item'}
                    className={`max-w-[220px] truncate px-2 py-1.5 font-mono ${has ? 'text-ink' : 'text-ink-3'}`}
                  >
                    {text}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      {items.length > ROWS_MAX && (
        <p className="border-t border-line px-2 py-1.5 text-xs text-ink-3">
          Showing the first {ROWS_MAX} of {items.length}.
        </p>
      )}
    </div>
  );
}
