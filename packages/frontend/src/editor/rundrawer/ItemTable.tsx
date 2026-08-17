/**
 * A list of §17.1 items as a grid: `#`, then one column per field anyone
 * emitted.
 *
 * One renderer, two callers. The node panel has printed a step's output this
 * way since T1.5 (`NodeOutputPreview`) and the run drawer's detail pane (A4)
 * has to print the same items in the same shape — and the moment those are two
 * components, they are two answers to one question, drifting a column apart
 * every time someone improves one of them. So the table lives here and both
 * call it.
 *
 * Two rules the table owes the reader, both of which look like details and are
 * not:
 *
 * - **Columns are the union of the shown items' keys, in first-seen order.**
 *   A run where item 2 carries a field item 1 does not is exactly the case
 *   worth seeing; taking the columns from the first item hides it.
 * - **A missing field is `—`, a present null is `null`.** "This item does not
 *   have it" and "it has it and it is empty" are different answers, and the
 *   difference is usually the bug being hunted.
 */

import { Table, TableFrame, Td, Th, Tr } from '../../components/ui';
import { cn } from '../../lib/utils';
import type { PinnedItem } from '../types';

/** The drawer's cap. Past this the table has stopped being something a person
 *  reads and become something they scroll — and the run detail page is the
 *  surface for that. */
export const ITEM_TABLE_MAX = 50;

export interface ItemTableProps {
  items: readonly PinnedItem[];
  /** How many rows to draw before the footer takes over. */
  max?: number;
  /** The table's accessible name — what these items *are*, in this context. */
  label: string;
  /** Appended to the "showing N of M" footer by callers that offer a way to
   *  see the rest (the panel's JSON view does). */
  footerHint?: string;
  /** The index the first row is numbered with. `1` everywhere today; it exists
   *  so a paged view can keep numbering items by their real position rather
   *  than restarting at 1 on page two, which would make "at item 34" a lie. */
  startIndex?: number;
}

export function ItemTable({
  items,
  max = ITEM_TABLE_MAX,
  label,
  footerHint,
  startIndex = 1,
}: ItemTableProps) {
  const shown = items.slice(0, max);
  const columns = unionColumns(shown);

  if (shown.length === 0) {
    return <p className="text-sm text-ink-3">There are no items to show.</p>;
  }

  return (
    <div className="flex flex-col gap-1.5">
      {/* The shared table primitives, not hand-rolled markup: this is the same
          "rows of records" the run pages render, and a second table style
          inside the editor is how two of them end up 4px apart. */}
      <TableFrame label={label}>
        <Table>
          <thead>
            <Tr>
              <Th numeric className="w-10">
                #
              </Th>
              {columns.map((column) => (
                <Th key={column}>{column}</Th>
              ))}
            </Tr>
          </thead>
          <tbody>
            {shown.map((item, index) => (
              <Tr key={index}>
                <Td numeric className="w-10 font-mono text-xs text-ink-3">
                  {startIndex + index}
                </Td>
                {columns.map((column) => (
                  <Td
                    key={column}
                    className={cn(
                      'max-w-[240px] truncate font-mono text-xs',
                      !hasField(item, column) && 'text-ink-3',
                    )}
                  >
                    {cellText((item.json ?? {})[column], hasField(item, column))}
                  </Td>
                ))}
              </Tr>
            ))}
          </tbody>
        </Table>
      </TableFrame>
      {items.length > shown.length && (
        <p className="text-xs text-ink-3">
          Showing {shown.length} of {items.length.toLocaleString()} items
          {footerHint ? ` — ${footerHint}` : ''}
        </p>
      )}
    </div>
  );
}

/** Every key any shown item carries, in the order they were first met. */
export function unionColumns(items: readonly PinnedItem[]): string[] {
  const columns: string[] = [];
  for (const item of items) {
    for (const key of Object.keys(item.json ?? {})) {
      if (!columns.includes(key)) columns.push(key);
    }
  }
  return columns;
}

function hasField(item: PinnedItem, column: string): boolean {
  return Object.hasOwn(item.json ?? {}, column);
}

/** One cell. `present` separates an absent field from a present `undefined`,
 *  which JSON cannot carry but a client-side item can. */
export function cellText(value: unknown, present = true): string {
  if (!present || value === undefined) return '—';
  if (value === null) return 'null';
  if (typeof value === 'string') return value;
  return JSON.stringify(value);
}
