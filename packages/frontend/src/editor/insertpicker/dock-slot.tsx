/**
 * One dock, many triggers.
 *
 * The `dock` frame (design spec §A3) is a column portalled into the editor
 * grid's own overlay host and positioned against `--inspector-w`. Every dock
 * lands in exactly the same place, which was fine while the only caller was the
 * Code step: one card, one `{ } Insert data` button, one dock.
 *
 * An expression field is not like that. A Set step's card has a "Use data
 * from…" per *row*, and a panel can hold a dozen params — so without an
 * arbiter, opening a second picker while the first is docked stacks two
 * identical columns on top of each other, and the one underneath is
 * unreachable and invisible.
 *
 * So the dock is a **slot**: one holder at a time, and a new claim evicts the
 * old one. Deliberately *not* a queue or a stack — "go back to the previous
 * dock when this one closes" is a history nobody asked for, and the author's
 * last click is always what they meant.
 *
 * Outside a provider every picker owns the slot, which is the right answer for
 * the surfaces that render an expression field with no panel around them (the
 * crew member inspector, an extension's config form): there is nothing there to
 * collide with, and a missing provider must not make a control inert. Same rule
 * `useInsertTarget` follows for the same reason.
 */

import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';

interface DockSlotValue {
  owner: string | null;
  claim: (id: string) => void;
  release: (id: string) => void;
}

const DockSlotContext = createContext<DockSlotValue | null>(null);

export function InsertDockSlotProvider({
  resetKey,
  children,
}: {
  /** Cleared when this changes — the selected step. A claim held by a field
   *  that has since unmounted would keep every other dock shut. */
  resetKey?: string;
  children: ReactNode;
}) {
  const [owner, setOwner] = useState<string | null>(null);
  const claim = useCallback((id: string) => setOwner(id), []);
  /* Conditional, like `insert-target.tsx`'s: a trailing release from the
     picker that was just evicted must not wipe the claim its evictor made. */
  const release = useCallback(
    (id: string) => setOwner((current) => (current === id ? null : current)),
    [],
  );
  const value = useMemo(() => ({ owner, claim, release }), [owner, claim, release]);
  // `resetKey` is read through a key rather than an effect: remounting the
  // provider clears the claim without a render-then-clear flash.
  return (
    <DockSlotContext.Provider key={resetKey} value={value}>
      {children}
    </DockSlotContext.Provider>
  );
}

export interface DockSlot {
  /** True when this picker may draw its dock. */
  owned: boolean;
  /** True when no picker holds the slot. Not the same as `!owned`: the one
   *  frame between "open" and "claim" is also `!owned`, and treating that as
   *  eviction folds the picker shut the moment it opens — which is how
   *  `{ } Insert data` went inert inside `InsertDockSlotProvider`. */
  vacant: boolean;
  claim: () => void;
  release: () => void;
}

export function useDockSlot(id: string): DockSlot {
  const context = useContext(DockSlotContext);
  const claim = useCallback(() => context?.claim(id), [context, id]);
  const release = useCallback(() => context?.release(id), [context, id]);
  return {
    owned: context === null || context.owner === id,
    vacant: context === null || context.owner === null,
    claim,
    release,
  };
}
