/* Chat run grouping (A3/A4): a chat leaves one run per turn, and the run lists
 * fold a conversation's turns into one row. This is what both lists — `/runs`
 * and the editor's run drawer — agree on: whether to group, remembered per
 * viewer (O2), and the words a conversation row is labelled with.
 *
 * The labels say "turns", never "messages": a turn parked on `awaiting_human`
 * takes several messages and is still one run.
 */

import { useCallback, useState } from 'react';

const GROUP_KEY = 'tamtree.runs.groupChats';

/** Grouped unless the viewer turned it off. Never throws (see `list-view.ts`). */
export function readGroupChats(): boolean {
  try {
    return localStorage.getItem(GROUP_KEY) !== 'off';
  } catch {
    return true;
  }
}

export function writeGroupChats(grouped: boolean): void {
  try {
    localStorage.setItem(GROUP_KEY, grouped ? 'on' : 'off');
  } catch {
    // storage unavailable: the choice still applies for this page view
  }
}

/** The remembered "Group chats" choice as state, shared by both run lists. */
export function useGroupChats(): [boolean, (grouped: boolean) => void] {
  const [grouped, setGroupedState] = useState(readGroupChats);
  const setGrouped = useCallback((next: boolean) => {
    setGroupedState(next);
    writeGroupChats(next);
  }, []);
  return [grouped, setGrouped];
}

function turnsWord(count: number): string {
  return count === 1 ? 'turn' : 'turns';
}

/** The conversation row's chip: `Chat · 12 turns`. */
export function chatTurnsLabel(turns: number): string {
  return `Chat · ${turns} ${turnsWord(turns)}`;
}

/** A chat turn's own label: `Turn 3`, or nothing for a run outside a chat. */
export function turnLabel(turn: number | null | undefined): string | null {
  return turn ? `Turn ${turn}` : null;
}

/**
 * O1's match count, shown beside the latest turn's status while a status or
 * checks filter is on — otherwise a chat whose latest turn is Done looks wrong
 * under "Only runs that failed". `null` when nothing is filtered: every turn
 * matched, and saying so is noise.
 *
 * "failed" is the one status worth its own verb; every other filter "matches".
 */
export function matchCountLabel(
  group: { turns: number; matching_turns: number },
  filter: { status: string; trustStatus: string },
): string | null {
  if (!filter.status && !filter.trustStatus) return null;
  const verb = filter.status === 'failed' && !filter.trustStatus ? 'failed' : 'matched';
  return `${group.matching_turns} of ${group.turns} ${turnsWord(group.turns)} ${verb}`;
}
