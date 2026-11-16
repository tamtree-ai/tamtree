import { beforeEach, describe, expect, it, vi } from 'vitest';

import { renderHook, act } from '@testing-library/react';

import { readCollapsed, useCollapsedGroups, writeCollapsed } from './nav-groups';

describe('nav-groups', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('falls back to the defaults on a first visit', () => {
    expect([...readCollapsed(['Quality', 'Connect'])]).toEqual(['Quality', 'Connect']);
  });

  /* The distinction the JSON encoding exists for: "every group expanded" is a
     real answer that must survive a reload, not a missing one to re-default. */
  it('reads a stored empty set as every group expanded', () => {
    writeCollapsed([]);
    expect([...readCollapsed(['Quality'])]).toEqual([]);
  });

  it('round-trips a collapsed set', () => {
    writeCollapsed(new Set(['Build']));
    expect([...readCollapsed()]).toEqual(['Build']);
  });

  it('ignores garbage and non-string entries rather than trusting them', () => {
    localStorage.setItem('tamtree.nav.collapsed.v2', 'not json');
    expect([...readCollapsed(['Connect'])]).toEqual(['Connect']);

    localStorage.setItem('tamtree.nav.collapsed.v2', '{"Build":true}');
    expect([...readCollapsed(['Connect'])]).toEqual(['Connect']);

    localStorage.setItem('tamtree.nav.collapsed.v2', '["Build",7,null]');
    expect([...readCollapsed()]).toEqual(['Build']);
  });

  /* localStorage throws rather than returning null under blocked cookies and in
     private-mode Safari; a remembered fold is worth less than a sidebar. */
  it('survives a throwing localStorage on both read and write', () => {
    const boom = () => {
      throw new Error('denied');
    };
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(boom);
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(boom);

    expect([...readCollapsed(['Quality'])]).toEqual(['Quality']);
    expect(() => writeCollapsed(['Quality'])).not.toThrow();

    vi.restoreAllMocks();
  });

  describe('accordion', () => {
    const ALL = ['Library', 'Set up', 'Improve'];

    it('opening a group folds the others', () => {
      const { result } = renderHook(() => useCollapsedGroups(ALL));
      act(() => result.current.toggle('Set up'));
      expect([...result.current.collapsed].sort()).toEqual(['Improve', 'Library']);
      act(() => result.current.toggle('Improve'));
      expect([...result.current.collapsed].sort()).toEqual(['Library', 'Set up']);
    });

    it('closing the open group folds it and leaves the rest', () => {
      const { result } = renderHook(() => useCollapsedGroups(ALL));
      act(() => result.current.toggle('Set up'));
      act(() => result.current.toggle('Set up'));
      expect([...result.current.collapsed].sort()).toEqual(ALL.slice().sort());
    });

    it('never folds the locked group, never draws it folded, and spares it when another opens', () => {
      const { result } = renderHook(() => useCollapsedGroups(ALL, 'Set up'));
      expect(result.current.collapsed.has('Set up')).toBe(false);
      act(() => result.current.toggle('Set up'));
      expect(result.current.collapsed.has('Set up')).toBe(false);
      act(() => result.current.toggle('Library'));
      expect([...result.current.collapsed]).toEqual(['Improve']);
    });

    it('folds every other group on landing, leaving the locked one open', () => {
      const { result } = renderHook(() => useCollapsedGroups(ALL, 'Set up'));
      expect(result.current.collapsed.has('Set up')).toBe(false);
      expect(JSON.parse(localStorage.getItem('tamtree.nav.collapsed.v2') ?? 'null')).not.toContain(
        'Set up',
      );
    });
  });
});
