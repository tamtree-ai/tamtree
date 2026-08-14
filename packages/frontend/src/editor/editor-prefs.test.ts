import { beforeEach, describe, expect, it, vi } from 'vitest';

import {
  FOCUS_MODE_DEFAULT,
  readDockOpen,
  readFocusMode,
  writeDockOpen,
  writeFocusMode,
} from './editor-prefs';

beforeEach(() => {
  // Unstub *first*: the storage-unavailable tests replace `localStorage` with a
  // throwing stub that has no `clear`, so clearing before restoring blows up in
  // the next test's setup rather than in the test that caused it.
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('the composer dock preference', () => {
  it('is open on a first visit, so the composer is discoverable', () => {
    expect(readDockOpen()).toBe(true);
  });

  it('remembers a collapse, and a re-open', () => {
    writeDockOpen(false);
    expect(readDockOpen()).toBe(false);
    writeDockOpen(true);
    expect(readDockOpen()).toBe(true);
  });

  it('is one preference for the whole editor, not one per workflow', () => {
    // Whether you want an AI composer beside your canvas is a fact about you.
    writeDockOpen(false);
    expect(localStorage.getItem('tamtree.editor.dock')).toBe('0');
    expect(Object.keys(localStorage)).toHaveLength(1);
  });
});

describe('the focus-mode preference', () => {
  it('lands in focus mode by default', () => {
    expect(FOCUS_MODE_DEFAULT).toBe(true);
    expect(readFocusMode('flow-1')).toBe(true);
  });

  it('is remembered per flow', () => {
    // A flow you keep publishing wants its toolbar; one you are drafting wants
    // the screen. Which you are looking at is what decides.
    writeFocusMode('flow-1', false);
    expect(readFocusMode('flow-1')).toBe(false);
    expect(readFocusMode('flow-2')).toBe(true);
  });

  it('keeps a deliberate opt-out rather than re-reading it as "unset"', () => {
    // The bug this guards: storing only the non-default value and treating an
    // absent key as "default" is fine — storing `false` as an empty string, or
    // reading `'0'` as falsy-therefore-absent, would silently re-enable focus
    // mode on the next open.
    writeFocusMode('flow-1', false);
    expect(localStorage.getItem('tamtree.editor.focus.flow-1')).toBe('0');
    expect(readFocusMode('flow-1')).toBe(false);
  });
});

describe('when localStorage is unavailable', () => {
  /** Private-mode Safari and a blocked-cookies setting both *throw* here rather
   *  than returning null. A remembered preference is worth less than an editor
   *  that renders. */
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

  it('falls back to the defaults on read', () => {
    breakStorage();
    expect(readDockOpen()).toBe(true);
    expect(readFocusMode('flow-1')).toBe(FOCUS_MODE_DEFAULT);
  });

  it('swallows a failed write rather than taking the editor down with it', () => {
    breakStorage();
    expect(() => writeDockOpen(false)).not.toThrow();
    expect(() => writeFocusMode('flow-1', false)).not.toThrow();
  });
});
