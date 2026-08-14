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
 * **A fold is the user's standing answer and nothing overrides it.** An earlier
 * cut auto-unfolded whichever group held the current route, so a rail item
 * reached from outside the sidebar was never hidden — but that unfold was
 * written back to storage, so folding Connect while working inside Connect
 * lasted exactly until the next reload. A control that does not stay put is
 * worse than an unhelpful one. Where you are is still answered, by the bar's
 * breadcrumb.
 *
 * Guarded on both sides: `localStorage` throws rather than returning null under
 * a blocked-cookies setting and in private-mode Safari, and a remembered
 * preference is worth less than a sidebar that renders.
 */

import { useCallback, useState } from 'react';

const KEY = 'tamtree.nav.collapsed';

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
  collapsed: Set<string>;
  toggle: (label: string) => void;
}

/**
 * The remembered collapse state as state. `defaults` applies only on a first
 * visit; after that the stored set wins, including when it is empty.
 */
export function useCollapsedGroups(defaults: readonly string[] = []): CollapsedGroups {
  const [collapsed, setCollapsed] = useState<Set<string>>(() => readCollapsed(defaults));

  const toggle = useCallback((label: string) => {
    setCollapsed((prev) => {
      const next = new Set(prev);
      // delete() reports whether it removed anything, which is exactly the
      // "was it collapsed" question this toggle turns on.
      if (!next.delete(label)) next.add(label);
      writeCollapsed(next);
      return next;
    });
  }, []);

  return { collapsed, toggle };
}
