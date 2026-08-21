import { beforeEach, describe, expect, it, vi } from 'vitest';

import {
  isFavoriteField,
  pushRecentField,
  readFavoriteFields,
  readRecentFields,
  RECENT_FIELDS_MAX,
  toggleFavoriteField,
} from './field-prefs';

beforeEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('recent fields', () => {
  it('is empty for a flow that has never inserted anything', () => {
    expect(readRecentFields('flow-1')).toEqual([]);
  });

  it('remembers an insert, most recent first', () => {
    pushRecentField('flow-1', { stepId: 'fetch_user', fieldId: 'email' });
    pushRecentField('flow-1', { stepId: 'fetch_user', fieldId: 'user_id' });
    expect(readRecentFields('flow-1')).toEqual([
      { stepId: 'fetch_user', fieldId: 'user_id' },
      { stepId: 'fetch_user', fieldId: 'email' },
    ]);
  });

  it('moves a repeated pick to the front rather than duplicating it', () => {
    pushRecentField('flow-1', { stepId: 's1', fieldId: 'a' });
    pushRecentField('flow-1', { stepId: 's1', fieldId: 'b' });
    pushRecentField('flow-1', { stepId: 's1', fieldId: 'a' });
    expect(readRecentFields('flow-1')).toEqual([
      { stepId: 's1', fieldId: 'a' },
      { stepId: 's1', fieldId: 'b' },
    ]);
  });

  it('never grows past the row it has to fit in', () => {
    for (let i = 0; i < RECENT_FIELDS_MAX + 4; i++) {
      pushRecentField('flow-1', { stepId: 's1', fieldId: `field${i}` });
    }
    const recent = readRecentFields('flow-1');
    expect(recent).toHaveLength(RECENT_FIELDS_MAX);
    // The oldest fall off the end, not the front.
    expect(recent[0]).toEqual({ stepId: 's1', fieldId: `field${RECENT_FIELDS_MAX + 3}` });
  });

  it('does not confuse two steps that happen to share a field id', () => {
    // `CatalogField.id` is only stable within its step — two upstream steps
    // can each have an "email" field, and they must not collapse into one
    // recency entry.
    pushRecentField('flow-1', { stepId: 'trigger', fieldId: 'email' });
    pushRecentField('flow-1', { stepId: 'fetch_user', fieldId: 'email' });
    expect(readRecentFields('flow-1')).toEqual([
      { stepId: 'fetch_user', fieldId: 'email' },
      { stepId: 'trigger', fieldId: 'email' },
    ]);
  });

  it('is scoped to the flow, not shared across every open workflow', () => {
    pushRecentField('flow-1', { stepId: 's1', fieldId: 'a' });
    expect(readRecentFields('flow-2')).toEqual([]);
  });

  it('reads a corrupt or wrongly-shaped entry as "no recents"', () => {
    localStorage.setItem('tamtree.insert.recent:flow-1', 'not json');
    expect(readRecentFields('flow-1')).toEqual([]);
    localStorage.setItem('tamtree.insert.recent:flow-1', '{"nope":1}');
    expect(readRecentFields('flow-1')).toEqual([]);
    // A malformed entry (no `::`) is dropped rather than crashing the parse.
    localStorage.setItem('tamtree.insert.recent:flow-1', '["ok::1", "malformed", 7, null]');
    expect(readRecentFields('flow-1')).toEqual([{ stepId: 'ok', fieldId: '1' }]);
  });
});

describe('favourite fields', () => {
  it('is empty, and unstarred, for a flow with no favourites', () => {
    expect(readFavoriteFields('flow-1')).toEqual([]);
    expect(isFavoriteField('flow-1', { stepId: 's1', fieldId: 'a' })).toBe(false);
  });

  it('stars on the first toggle, unstars on the second', () => {
    const ref = { stepId: 's1', fieldId: 'a' };
    expect(toggleFavoriteField('flow-1', ref)).toBe(true);
    expect(isFavoriteField('flow-1', ref)).toBe(true);
    expect(toggleFavoriteField('flow-1', ref)).toBe(false);
    expect(isFavoriteField('flow-1', ref)).toBe(false);
  });

  it('carries no cap — a favourite is a choice, not a shortcut that ages out', () => {
    for (let i = 0; i < RECENT_FIELDS_MAX + 10; i++) {
      toggleFavoriteField('flow-1', { stepId: 's1', fieldId: `f${i}` });
    }
    expect(readFavoriteFields('flow-1')).toHaveLength(RECENT_FIELDS_MAX + 10);
  });

  it('reads a corrupt entry as "nothing starred"', () => {
    localStorage.setItem('tamtree.insert.favs:flow-1', 'not json');
    expect(readFavoriteFields('flow-1')).toEqual([]);
  });
});

describe('when localStorage is unavailable', () => {
  function breakStorage() {
    vi.stubGlobal('localStorage', {
      getItem: () => {
        throw new Error('denied');
      },
      setItem: () => {
        throw new Error('denied');
      },
    });
  }

  it('falls back to empty on read, and does not throw on write', () => {
    breakStorage();
    expect(readRecentFields('flow-1')).toEqual([]);
    expect(readFavoriteFields('flow-1')).toEqual([]);
    expect(() => pushRecentField('flow-1', { stepId: 's1', fieldId: 'a' })).not.toThrow();
    expect(() => toggleFavoriteField('flow-1', { stepId: 's1', fieldId: 'a' })).not.toThrow();
  });
});
