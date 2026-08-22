/**
 * Design spec §A3's frame table, as one pure function of viewport width and
 * the caller's opt-in, plus the `matchMedia` hook that feeds it live width —
 * the "sheet/popover/dock" decision `InsertPicker` renders from.
 *
 * | Frame     | When                                    |
 * |-----------|------------------------------------------|
 * | `sheet`   | `< SHEET_BELOW_PX`                        |
 * | `dock`    | `>= DOCK_AT_OR_ABOVE_PX` **and** opted in |
 * | `popover` | everything else                           |
 *
 * `>= DOCK_AT_OR_ABOVE_PX` without the opt-in falls back to `popover`, not
 * `dock` — the dock is Code step/⌘E-workspace-only furniture (§A3), and every
 * other caller (an expression field, a mapping table) gets the same popover a
 * 1280px window gave it before this file existed.
 */
import { useEffect, useState } from 'react';

/** Below this the picker is a bottom sheet rather than an anchored popover.
 *  A *width* query, unlike the `pointer: coarse` floor on tap targets: this
 *  one is about space, and a narrow window on a laptop has the same problem.
 *
 *  T3.11's number, and its argument, carried over verbatim when
 *  `InsertDataMenu` — where both used to live — was retired: a 300px popover
 *  anchored to a field inside a panel that is itself an overlay is a box you
 *  cannot reach the bottom of on a tablet, and Radix's anchoring has nowhere
 *  to put it. */
export const SHEET_BELOW_PX = 1024;

/** The dock's own floor. A 1280px tablet is still a finger (design spec's own
 *  argument for why this is a second, independent width query rather than the
 *  same one `SHEET_BELOW_PX` answers) — width decides the frame, `pointer:
 *  coarse` decides the tap-target floor, and this codebase already keeps
 *  those two questions apart. */
export const DOCK_AT_OR_ABOVE_PX = 1280;

export type PickerFrame = 'sheet' | 'popover' | 'dock';

/** The table above, as code. No DOM read here — every caller (the hook below,
 *  and `frame.test.ts`) supplies the width, so this half of the decision is
 *  pinned down by a plain unit test rather than a `matchMedia` stub. */
export function resolvePickerFrame(viewportWidth: number, wantsDock: boolean): PickerFrame {
  if (viewportWidth < SHEET_BELOW_PX) return 'sheet';
  if (wantsDock && viewportWidth >= DOCK_AT_OR_ABOVE_PX) return 'dock';
  return 'popover';
}

/** One `matchMedia` query, watched. Both callers below ask a question whose
 *  *unanswered* state (no `window.matchMedia` at all — every render in a
 *  jsdom test that has not stubbed it) must read as "no" rather than "yes": a narrow-query default of
 *  "yes" would make every untouched test believe the window is a phone, and a
 *  dock-eligible-width default of "yes" would dock a picker no test ever
 *  asked to widen the window for. Phrasing both queries as "is it cramped /
 *  is it wide enough" and defaulting unanswered to `false` is what makes that
 *  true for both at once — see `usePickerFrame`. */
/** Exported for Phase 5's `(pointer: fine)` query (`InsertPicker.tsx`'s drag
 *  source) — the same "unanswered reads as false" contract this file's own
 *  two queries already rely on applies there too: an environment with no
 *  `matchMedia` should not advertise a drag it may not be able to honour. */
export function useMediaMatches(query: string): boolean {
  const [matches, setMatches] = useState(
    () => typeof window !== 'undefined' && Boolean(window.matchMedia?.(query).matches),
  );
  useEffect(() => {
    const media = window.matchMedia?.(query);
    if (!media) return;
    // Re-synced on mount as well as on change: the query string can change
    // between renders (it doesn't today, but the effect's own dep makes that
    // safe), and a stale `matches` from a different width would otherwise
    // survive until the next resize.
    setMatches(media.matches);
    const onChange = () => setMatches(media.matches);
    media.addEventListener('change', onChange);
    return () => media.removeEventListener('change', onChange);
  }, [query]);
  return matches;
}

/** The frame `InsertPicker` renders as, live. `wantsDock` is the caller's own
 *  opt-in (§A3: "Code step and the ⌘E workspace only") — every other caller
 *  passes `false` (or omits it) and never sees `dock`, whatever the window.
 *
 *  The sheet query is `InsertDataMenu`'s `useIsNarrow`, verbatim (same
 *  `max-width` phrasing and the same `SHEET_BELOW_PX - 1`) — not a
 *  `min-width` inverse of it, so an environment with no `matchMedia` at all
 *  answers "not narrow" the same way `InsertDataMenu`'s own tests already
 *  rely on, rather than "sheet" by default. */
export function usePickerFrame(wantsDock: boolean): PickerFrame {
  const narrow = useMediaMatches(`(max-width: ${SHEET_BELOW_PX - 1}px)`);
  const dockWide = useMediaMatches(`(min-width: ${DOCK_AT_OR_ABOVE_PX}px)`);
  if (narrow) return 'sheet';
  if (wantsDock && dockWide) return 'dock';
  return 'popover';
}
