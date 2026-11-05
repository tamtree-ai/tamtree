import { afterEach, describe, expect, it } from 'vitest';

import {
  chatTurnsLabel,
  matchCountLabel,
  readGroupChats,
  turnLabel,
  writeGroupChats,
} from './run-grouping';

afterEach(() => localStorage.clear());

describe('run grouping', () => {
  it('groups unless the viewer turned it off, and survives junk in storage', () => {
    expect(readGroupChats()).toBe(true);
    writeGroupChats(false);
    expect(readGroupChats()).toBe(false);
    localStorage.setItem('tamtree.runs.groupChats', '{garbage');
    expect(readGroupChats()).toBe(true);
  });

  it('counts turns, never messages', () => {
    expect(chatTurnsLabel(1)).toBe('Chat · 1 turn');
    expect(chatTurnsLabel(12)).toBe('Chat · 12 turns');
    expect(turnLabel(3)).toBe('Turn 3');
    expect(turnLabel(null)).toBeNull();
  });

  it('shows a match count only while a status or checks filter is on', () => {
    const group = { turns: 4, matching_turns: 3 };
    expect(matchCountLabel(group, { status: '', trustStatus: '' })).toBeNull();
    expect(matchCountLabel(group, { status: 'failed', trustStatus: '' })).toBe(
      '3 of 4 turns failed',
    );
    expect(matchCountLabel(group, { status: 'running', trustStatus: '' })).toBe(
      '3 of 4 turns matched',
    );
    expect(matchCountLabel(group, { status: '', trustStatus: 'flagged' })).toBe(
      '3 of 4 turns matched',
    );
  });
});
