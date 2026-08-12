/**
 * Ticks a component every `intervalMs` so derived relative-time strings
 * (`relativeTime(iso)`) stay fresh without a data refetch — the value
 * itself never changes, only the reason to re-render does.
 */

import { useEffect, useState } from 'react';

export function useNow(intervalMs = 30_000): number {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), intervalMs);
    return () => clearInterval(id);
  }, [intervalMs]);

  return now;
}
