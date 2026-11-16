/* Which sidebar nav groups are collapsed, and where that is remembered.
 *
 * The rail carries ~20 destinations across four groups. Overview and Build are
 * where the work happens; Quality and Connect are where you go to set something
 * up once — so the rail opens with the first two expanded and the last two
 * folded away, and remembers whatever you change it to.
 *
 * Groups are keyed by label, so renaming a group forgets its state. That is the
 * right trade against inventing a second identifier that has to be kept in sync
 * with the label nobody would think to look for.
 *
 * **The group holding the current page is locked open** (see
 * `useCollapsedGroups`). The lock is display-only and is never written to
 * storage, so leaving the page restores whatever you had chosen.
 *
 * Guarded on both sides: `localStorage` throws rather than returning null under
 * a blocked-cookies setting and in private-mode Safari, and a remembered
 * preference is worth less than a sidebar that renders.
 */

import { useCallback, useEffect, useState } from 'react';

// v2: the groups were renamed and regrouped (nav-focus), so the old labels
// would read as "everything open". Resetting once is the accepted cost.
const KEY = 'tamtree.nav.collapsed.v2';

/** Reads the collapsed groups. Never throws; anything unparseable is `fallback`. */
export function readCollapsed(fallback: readonly string[] = []): Set<string> {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw === null) return new Set(fallback);
    const parsed: unknown = JSON.parse(raw);
    // A stored `[]` is a real answer — every group expanded — not a missing one.
    if (!Array.isArray(parsed)) return new Set(fallback);
    return new Set(parsed.filter((label): label is string => typeof label === 'string'));
  } catch {
    return new Set(fallback);
  }
}

/** Remembers the collapsed groups. Never throws; the change still applies now. */
export function writeCollapsed(labels: Iterable<string>): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(Array.from(labels)));
  } catch {
    // storage unavailable: the change still applies for this page view
  }
}

export interface CollapsedGroups {
  /** What to draw as folded. Never contains the `locked` group. */
  collapsed: Set<string>;
  toggle: (label: string) => void;
}

/**
 * The remembered collapse state as state. `defaults` is both the first-visit
 * answer and the full list of foldable groups.
 *
 * **One open at a time.** Opening a group folds the other foldable ones, so the
 * rail stays about one task. **The group you are standing in is `locked`:** it
 * always draws open, cannot be folded, and opening another group leaves it be —
 * the active page is never hidden. (An earlier cut let a fold win even then;
 * the rail grew too long for that to stay kind.)
 */
export function useCollapsedGroups(
  defaults: readonly string[] = [],
  locked: string | null = null,
  pathname: string = '',
): CollapsedGroups {
  const [stored, setStored] = useState<Set<string>>(() => readCollapsed(defaults));

  // On every landing (refresh or nav click) only the group holding the page may
  // be open: none for a main-list page, otherwise just the locked one.
  useEffect(() => {
    const next = new Set(defaults.filter((label) => label !== locked));
    setStored(next);
    writeCollapsed(next);
    // Keyed on the route, not on `defaults` identity, so it fires per navigation.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pathname, locked]);

  const toggle = useCallback(
    (label: string) => {
      if (label === locked) return;
      setStored((prev) => {
        let next: Set<string>;
        if (prev.has(label)) {
          // Opening: everything else foldable folds, except the locked group.
          next = new Set(defaults.filter((other) => other !== label && other !== locked));
        } else {
          next = new Set(prev);
          next.add(label);
        }
        writeCollapsed(next);
        return next;
      });
    },
    [defaults, locked],
  );

  const collapsed = new Set(stored);
  if (locked) collapsed.delete(locked);
  return { collapsed, toggle };
}
