import { act, renderHook } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import {
  FOCUS_MODE_DEFAULT,
  pushRecentStep,
  readDockOpen,
  readDrawerHeight,
  readFocusMode,
  readInspectorWidth,
  readRecentSteps,
  RECENT_STEPS_MAX,
  resetEditorLayout,
  useDockOpen,
  useLayoutReset,
  writeDockOpen,
  writeDrawerHeight,
  writeFocusMode,
  writeInspectorWidth,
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

describe('recently used steps', () => {
  it('starts empty and records most-recent-first', () => {
    expect(readRecentSteps()).toEqual([]);
    pushRecentStep('tamtree.set');
    pushRecentStep('tamtree.sort');
    expect(readRecentSteps()).toEqual(['tamtree.sort', 'tamtree.set']);
  });

  it('moves a repeat pick to the front rather than duplicating it', () => {
    pushRecentStep('tamtree.set');
    pushRecentStep('tamtree.sort');
    pushRecentStep('tamtree.set');
    expect(readRecentSteps()).toEqual(['tamtree.set', 'tamtree.sort']);
  });

  it('never grows past the row it has to fit in', () => {
    for (let i = 0; i < RECENT_STEPS_MAX + 4; i++) pushRecentStep(`tamtree.step${i}`);
    const recent = readRecentSteps();
    expect(recent).toHaveLength(RECENT_STEPS_MAX);
    // The oldest fall off the end, not the front.
    expect(recent[0]).toBe(`tamtree.step${RECENT_STEPS_MAX + 3}`);
  });

  it('reads a corrupt or wrongly-shaped entry as "no recents"', () => {
    // No shortcut beats a dialog that will not open.
    localStorage.setItem('tamtree.editor.recent-steps', 'not json');
    expect(readRecentSteps()).toEqual([]);
    localStorage.setItem('tamtree.editor.recent-steps', '{"nope":1}');
    expect(readRecentSteps()).toEqual([]);
    localStorage.setItem('tamtree.editor.recent-steps', '["ok", 7, null]');
    expect(readRecentSteps()).toEqual(['ok']);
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

  it('still snaps the live docks back when Reset layout cannot clear storage', () => {
    breakStorage();
    const listener = vi.fn();
    const stop = subscribeForTest(listener);
    expect(() => resetEditorLayout()).not.toThrow();
    expect(listener).toHaveBeenCalledTimes(1);
    stop();
  });
});

/** `useLayoutReset` is a hook around a module-level set; mounting it bare keeps
 *  these tests about the reset rather than about React. Returns the unmount, so
 *  a test can prove an unmounted dock stops hearing about it. */
function subscribeForTest(listener: () => void): () => void {
  return renderHook(() => useLayoutReset(listener)).unmount;
}

describe('Reset layout (E6)', () => {
  it('forgets the dragged sizes and the docks that were closed', () => {
    writeDockOpen(false);
    writeDrawerHeight(420);
    writeInspectorWidth(660);

    resetEditorLayout();

    expect(readDockOpen()).toBe(true);
    expect(readDrawerHeight()).toBeNull();
    // C7's dock is the fifth key on the list, and back to "never dragged"
    // rather than to the viewport clamp written down here as a number.
    expect(readInspectorWidth()).toBeNull();
  });

  it('leaves focus mode and the recent steps alone', () => {
    // Focus mode's default is *on*, so resetting it would hide the toolbar the
    // button lives on; recents are a shortcut built from what you do, not a
    // layout.
    writeFocusMode('flow-1', false);
    pushRecentStep('http_request');

    resetEditorLayout();

    expect(readFocusMode('flow-1')).toBe(false);
    expect(readRecentSteps()).toEqual(['http_request']);
  });

  it('tells the live docks to let go only once the keys are already gone', () => {
    // Order is the whole subtlety: a listener that re-reads its key must not
    // find the old value still sitting there, or the reset lands next reload.
    writeDockOpen(false);
    let seen: boolean | null = null;
    const stop = subscribeForTest(() => {
      seen = readDockOpen();
    });

    resetEditorLayout();

    expect(seen).toBe(true);
    stop();
  });

  it('stops calling a dock that has unmounted', () => {
    const listener = vi.fn();
    subscribeForTest(listener)();
    resetEditorLayout();
    expect(listener).not.toHaveBeenCalled();
  });

  it('snaps a mounted dock back to open without waiting for a reload', () => {
    const { result } = renderHook(() => useDockOpen());
    act(() => result.current[1](false));
    expect(result.current[0]).toBe(false);

    act(() => resetEditorLayout());
    expect(result.current[0]).toBe(true);
  });
});
