/**
 * A `<th>` that doubles as a sort toggle, paired with `lib/sort.ts`'s
 * `useSort`. Matches the plain `<th className="px-4.5 py-2.5 font-semibold">`
 * markup already hand-rolled across the listing tables (`RunsPage`,
 * `FlowsPage`, …) so it drops into an existing `<thead>` without restyling
 * the row around it.
 */

import { ChevronDown, ChevronUp, ChevronsUpDown } from 'lucide-react';

import type { SortState } from '../../lib/sort';
import { cn } from '../../lib/utils';

export function SortableTh<K extends string>({
  label,
  sortKey,
  sort,
  onSort,
  align = 'left',
}: {
  label: string;
  sortKey: K;
  sort: SortState<K> | null;
  onSort: (key: K) => void;
  align?: 'left' | 'right';
}) {
  const active = sort?.key === sortKey;
  const Icon = active ? (sort.direction === 'asc' ? ChevronUp : ChevronDown) : ChevronsUpDown;
  return (
    <th className={cn('px-4.5 py-2.5 font-semibold', align === 'right' && 'text-right')}>
      <button
        type="button"
        aria-label={`Sort by ${label}`}
        aria-sort={active ? (sort.direction === 'asc' ? 'ascending' : 'descending') : 'none'}
        onClick={() => onSort(sortKey)}
        className={cn(
          'inline-flex items-center gap-1 hover:text-ink',
          active ? 'text-ink' : 'text-ink-3',
          align === 'right' && 'flex-row-reverse',
        )}
      >
        {label}
        <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden />
      </button>
    </th>
  );
}
