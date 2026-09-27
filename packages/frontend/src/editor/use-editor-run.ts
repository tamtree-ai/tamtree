/**
 * Which execution the editor is looking at — the one answer, in one place.
 *
 * **The rule this hook exists to enforce:** the editor is always looking at
 * exactly zero or one run; which one is written in the URL, and it never
 * changes without the user doing something.
 *
 * Before this, the answer was `run?.runId ?? latestRunId` — a derived fallback
 * chain nobody could see, set, or link to. `latestRunId` is a moving target
 * (a schedule fires, a teammate presses Run), so the drawer, the tree and the
 * whole canvas paint could swap to a *different* execution on the next
 * refetch, silently. And a link from a run page carried no run at all, so
 * "Open workflow" landed the reader on whatever had run most recently.
 *
 * So the run id lives in `?run=` on `/flows/:id/edit`:
 *
 * - **Absent is a real state**, not a gap to fill — *build mode*: no run is
 *   being shown, and nothing on the canvas claims otherwise (D4). Today's
 *   editor cannot *not* be showing a run, which is precisely why it invents
 *   one. Given somewhere honest to stand, the ambiguity has nowhere to live.
 * - **Only the user writes it** — the Run button, a row in the run list, a
 *   deep link, the chip's ✕. A run finishing, a poll, a schedule firing and a
 *   teammate's run never do.
 * - **A search param, not a nested route**, for the reason `?node=` already
 *   gives: the link survives being sent to whoever owns the workflow. It also
 *   composes — `?run=X&node=Y` is exactly what "open the step that failed"
 *   needs.
 *
 * There is no state to hoist here (unlike `useRunDrawer`/`useRunTree`, which
 * are hoisted because the drawer has two mount points): the URL *is* the
 * store, so the page and the canvas can each call this and cannot disagree.
 */

import { useCallback, useMemo } from 'react';
import { useLocation, useNavigate } from 'react-router';

import type { RunProgress } from './run';

/** The search param. Exported so links can be built without spelling it. */
export const RUN_PARAM = 'run';

/** `run`: a run is pinned and every run-shaped surface derives from it.
 *  `build`: none is, and none of them show anything. */
export type EditorRunMode = 'build' | 'run';

export interface EditorRunController {
  /** The pinned run, or `null` in build mode. The only run id the editor has. */
  runId: string | null;
  mode: EditorRunMode;
  /**
   * This session's live run — but *only* when it is the pinned one. Pin an
   * older run while your own is still going and this is `null`, because the
   * stream describes an execution the screen is not showing.
   */
  live: RunProgress | null;
  /** Show this run. `replace` for a run *started* here: pressing Run is an
   *  action, not navigation, so Back should return to where the user was. */
  pin: (runId: string, options?: { replace?: boolean }) => void;
  /** Back to build mode. */
  clear: (options?: { replace?: boolean }) => void;
}

/** A run's id, shortened to something a person can read back over a desk. Runs
 *  have no sequence number — the id is all there is — and six characters are
 *  enough to tell two of today's runs apart, which is the only comparison
 *  anyone makes here. The full id is a copy away on the run detail page.
 *
 *  **From the tail, not the head.** Run ids are UUIDv7 (`tamtree_kernel.ids`), so
 *  the leading hex digits are big-endian unix-epoch milliseconds — the first
 *  six are the top 24 bits of a 48-bit timestamp, which tick over once every
 *  2^24 ms, about every 4.7 hours. Taking them gave *every* run of an
 *  afternoon the same label: a run list where each row reads `#01a014`, and a
 *  chip that could not distinguish the run you just started from the one you
 *  were reading. The trailing digits are `rand_b`, 62 cryptographically random
 *  bits, so six of them are six that actually differ. */
export function shortRunId(runId: string): string {
  return runId.replace(/-/g, '').slice(-6);
}

/** §6.2: `queued → running → (awaiting_human ↔ running) → succeeded | failed |
 *  cancelled`. Anything short of the last three is a run still going, which is
 *  the question the canvas asks when it decides whether an unreached step is
 *  *blocked* (waiting its turn) or *skipped* (it will never run). An unknown
 *  or missing status is not in flight — a run we cannot describe must not
 *  leave the graph spinning. */
export function isRunInFlight(status: string | null | undefined): boolean {
  return status === 'queued' || status === 'running' || status === 'awaiting_human';
}

/**
 * Writing one search param of the editor's URL without disturbing the rest.
 *
 * Shared because the editor now has several: `?run=` (which run), `?node=`
 * (which step), and the drawer's run filters. Every one of them has to leave
 * the others exactly as it found them — `?run=X&node=Y` is precisely what
 * "open the step that failed" needs — and every one has to carry the router
 * state along, because the drill-in trail (T2.6) describes how this tab got
 * here and changing a filter is not leaving.
 *
 * `null` drops a param; `''` writes an empty one. The difference matters: for
 * `?runSince=` an empty value *is* a choice ("any time"), distinct from the
 * param being absent (the resting 30-day window) — the same convention
 * `RunsPage` already reads.
 */
export function useEditorParams() {
  const navigate = useNavigate();
  const { pathname, search, state } = useLocation();
  const params = useMemo(() => new URLSearchParams(search), [search]);

  const setParams = useCallback(
    (patch: Record<string, string | null>, options?: { replace?: boolean }) => {
      const next = new URLSearchParams(search);
      for (const [key, value] of Object.entries(patch)) {
        if (value === null) next.delete(key);
        else next.set(key, value);
      }
      const query = next.toString();
      if (query === search.replace(/^\?/, '')) return;
      navigate(
        { pathname, search: query ? `?${query}` : '' },
        { replace: options?.replace ?? false, state },
      );
    },
    [navigate, pathname, search, state],
  );

  return { params, setParams };
}

export function useEditorRun(session?: RunProgress | null): EditorRunController {
  const { params, setParams } = useEditorParams();

  const runId = params.get(RUN_PARAM) || null;

  const write = useCallback(
    (next: string | null, replace: boolean) => setParams({ [RUN_PARAM]: next }, { replace }),
    [setParams],
  );

  const pin = useCallback(
    (next: string, options?: { replace?: boolean }) => {
      // Re-pinning the run already showing is not a history entry.
      if (next === runId) return;
      write(next, options?.replace ?? false);
    },
    [runId, write],
  );

  const clear = useCallback(
    (options?: { replace?: boolean }) => {
      if (runId === null) return;
      write(null, options?.replace ?? false);
    },
    [runId, write],
  );

  return useMemo(
    () => ({
      runId,
      mode: runId ? 'run' : 'build',
      live: session && session.runId === runId ? session : null,
      pin,
      clear,
    }),
    [runId, session, pin, clear],
  );
}
