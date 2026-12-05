/**
 * How often a run list re-polls while some of its rows are still moving
 * (`queued` / `running`).
 *
 * Two bounds on what used to be a flat two seconds for as long as any row
 * moved:
 *
 * - **Pages.** An infinite list refetches every page it has loaded on each
 *   tick, so after scrolling ten pages a flat interval was ten requests every
 *   two seconds. The interval grows with the pages loaded, up to
 *   `RUN_POLL_MAX_MS`.
 * - **Quiet.** A run stuck in `running` (a worker that died, a run parked on
 *   an approval) kept the list polling forever. Once nothing in the list has
 *   changed for `RUN_POLL_QUIET_MS`, polling stops; a refetch that finds a
 *   change (window focus, a filter, a new run) starts it again.
 */
export const RUN_POLL_MS = 2_000;
export const RUN_POLL_MAX_MS = 10_000;
export const RUN_POLL_QUIET_MS = 5 * 60_000;

const lastChange = new WeakMap<object, { signature: string; since: number }>();

/** `query` is the react-query `Query` (stable per key); `signature` is any
 *  string that changes when the list's rows do, e.g. ids and statuses. */
export function runPollInterval(
  query: object,
  { moving, pages, signature, now = Date.now() }: { moving: boolean; pages: number; signature: string; now?: number },
): number | false {
  const seen = lastChange.get(query);
  if (!seen || seen.signature !== signature) lastChange.set(query, { signature, since: now });
  if (!moving) return false;
  const since = lastChange.get(query)?.since ?? now;
  if (now - since >= RUN_POLL_QUIET_MS) return false;
  return Math.min(RUN_POLL_MS * Math.max(1, pages), RUN_POLL_MAX_MS);
}
