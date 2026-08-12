import { act, renderHook } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { useSort } from './sort';

const rows = [
  { id: 'a', n: 3 },
  { id: 'b', n: 1 },
  { id: 'c', n: 2 },
];
const accessors = { n: (row: (typeof rows)[number]) => row.n };

describe('useSort', () => {
  it('leaves the original order alone until a column is picked', () => {
    const { result } = renderHook(() => useSort(rows, accessors));
    expect(result.current.sorted.map((r) => r.id)).toEqual(['a', 'b', 'c']);
  });

  it('sorts descending on first click, ascending on the second, then clears', () => {
    const { result } = renderHook(() => useSort(rows, accessors));

    act(() => result.current.toggleSort('n'));
    expect(result.current.sorted.map((r) => r.id)).toEqual(['a', 'c', 'b']);

    act(() => result.current.toggleSort('n'));
    expect(result.current.sorted.map((r) => r.id)).toEqual(['b', 'c', 'a']);

    act(() => result.current.toggleSort('n'));
    expect(result.current.sort).toBeNull();
    expect(result.current.sorted.map((r) => r.id)).toEqual(['a', 'b', 'c']);
  });

  it('starts a newly-picked column descending, replacing the old one', () => {
    const twoCol = { ...accessors, id: (row: (typeof rows)[number]) => row.id };
    const { result } = renderHook(() => useSort(rows, twoCol));

    act(() => result.current.toggleSort('n'));
    act(() => result.current.toggleSort('id'));
    expect(result.current.sort).toEqual({ key: 'id', direction: 'desc' });
    expect(result.current.sorted.map((r) => r.id)).toEqual(['c', 'b', 'a']);
  });
});
