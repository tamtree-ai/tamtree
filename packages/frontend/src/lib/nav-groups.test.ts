import { beforeEach, describe, expect, it, vi } from 'vitest';

import { readCollapsed, writeCollapsed } from './nav-groups';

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
    localStorage.setItem('tamtree.nav.collapsed', 'not json');
    expect([...readCollapsed(['Connect'])]).toEqual(['Connect']);

    localStorage.setItem('tamtree.nav.collapsed', '{"Build":true}');
    expect([...readCollapsed(['Connect'])]).toEqual(['Connect']);

    localStorage.setItem('tamtree.nav.collapsed', '["Build",7,null]');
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
});
