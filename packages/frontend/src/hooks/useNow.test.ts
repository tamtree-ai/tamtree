import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { useNow } from './useNow';

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

describe('useNow', () => {
  it('ticks on the given interval, forcing a re-render without new data', () => {
    const { result } = renderHook(() => useNow(1000));
    const first = result.current;

    act(() => vi.advanceTimersByTime(1000));
    expect(result.current).toBeGreaterThan(first);
  });

  it('does not tick before the interval elapses', () => {
    const { result } = renderHook(() => useNow(1000));
    const first = result.current;

    act(() => vi.advanceTimersByTime(500));
    expect(result.current).toBe(first);
  });
});
