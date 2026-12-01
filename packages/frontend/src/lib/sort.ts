/**
 * Client-side sort over currently-loaded rows — for tables backed by
 * cursor/"load more" pagination (e.g. `RunsPage`), where a true full-dataset
 * sort would need a server-side order param and keyset cursor per column.
 * One column active at a time; clicking a new column starts descending
 * (biggest/newest first, the common default); clicking the active column
 * flips direction, then clears back to the caller's original order.
 */

import { useMemo, useState } from 'react';

import type { SortState } from './compare';

export type { SortState } from './compare';

export function useSort<T, K extends string>(
  items: T[],
  accessors: Record<K, (item: T) => number | string>,
  initial: SortState<K> | null = null,
) {
  const [sort, setSort] = useState<SortState<K> | null>(initial);

  const sorted = useMemo(() => {
    if (!sort) return items;
    const accessor = accessors[sort.key];
    const factor = sort.direction === 'asc' ? 1 : -1;
    return [...items].sort((a, b) => {
      const av = accessor(a);
      const bv = accessor(b);
      if (av < bv) return -factor;
      if (av > bv) return factor;
      return 0;
    });
  }, [items, sort]);

  const toggleSort = (key: K) => {
    setSort((current) => {
      if (current?.key !== key) return { key, direction: 'desc' };
      return current.direction === 'desc' ? { key, direction: 'asc' } : null;
    });
  };

  return { sort, sorted, toggleSort };
}
