import { act, renderHook } from '@testing-library/react';
import { beforeEach, describe, expect, it } from 'vitest';

import { readDrawerHeight, resetEditorLayout, writeDrawerHeight } from '../editor-prefs';
import { DRAWER_DEFAULT_PX, defaultDrawerHeight } from './drawer-layout';
import { useRunDrawer } from './useRunDrawer';

beforeEach(() => {
  localStorage.clear();
});

describe('useRunDrawer', () => {
  it('opens at the height it was last dragged to', () => {
    writeDrawerHeight(420);
    const { result } = renderHook(() => useRunDrawer());
    expect(result.current.height).toBe(420);
  });

  it('opens taller for a conversation, unless it was dragged (F1)', () => {
    const { result, rerender } = renderHook(({ conversation }) => useRunDrawer('docked', { conversation }), {
      initialProps: { conversation: false },
    });
    expect(result.current.height).toBe(DRAWER_DEFAULT_PX);
    // A crew's definition can arrive after the drawer mounted.
    rerender({ conversation: true });
    expect(result.current.height).toBe(defaultDrawerHeight(window.innerHeight, true));
    expect(result.current.height).toBeGreaterThan(DRAWER_DEFAULT_PX);

    writeDrawerHeight(420);
    const dragged = renderHook(() => useRunDrawer('docked', { conversation: true }));
    expect(dragged.result.current.height).toBe(420);
  });

  it('leaves expanded on Esc, and reports whether it had anything to leave', () => {
    const { result } = renderHook(() => useRunDrawer());

    // Docked: nothing to do, and saying so is what lets the editor's escape
    // chain fall through to the selection behind it.
    let handled = false;
    act(() => {
      handled = result.current.collapseOverlay();
    });
    expect(handled).toBe(false);

    act(() => result.current.setMode('expanded'));
    act(() => {
      handled = result.current.collapseOverlay();
    });
    expect(handled).toBe(true);
    expect(result.current.mode).toBe('docked');
  });

  describe('resetLayout (E6)', () => {
    it('goes back to the opening height and forgets the dragged one', () => {
      writeDrawerHeight(420);
      const { result } = renderHook(() => useRunDrawer());

      act(() => result.current.resetLayout());

      expect(result.current.height).toBe(DRAWER_DEFAULT_PX);
      // Forgotten, not overwritten with the default: "never dragged" and
      // "dragged to exactly 270" are different states, and a reset leaves the
      // first one behind.
      expect(readDrawerHeight()).toBeNull();
    });

    it('brings the drawer back into the column from expanded, and up from collapsed', () => {
      const { result } = renderHook(() => useRunDrawer());

      act(() => result.current.setMode('expanded'));
      act(() => result.current.resetLayout());
      expect(result.current.mode).toBe('docked');

      act(() => result.current.setMode('collapsed'));
      act(() => result.current.resetLayout());
      expect(result.current.mode).toBe('docked');
    });

    it('follows the toolbar’s Reset layout without being wired to the toolbar', () => {
      // The button lives above the canvas, the drawer lives inside it; the
      // subscription in `editor-prefs` is what joins them.
      writeDrawerHeight(420);
      const { result } = renderHook(() => useRunDrawer());
      expect(result.current.height).toBe(420);

      act(() => resetEditorLayout());

      expect(result.current.height).toBe(DRAWER_DEFAULT_PX);
      expect(result.current.mode).toBe('docked');
    });
  });
});
