import { describe, expect, it } from 'vitest';

import { NAV_GROUPS, activeGroupLabel, isItemActive, navIconFor, visibleGroups } from './nav-map';

describe('nav-map', () => {
  it('has the planned rail: a core loop plus Library, Set up and Improve', () => {
    expect(NAV_GROUPS.map((g) => g.label)).toEqual(['Main', 'Library', 'Set up', 'Improve']);
    expect(NAV_GROUPS[0]!.collapsible).toBeFalsy();
    expect(NAV_GROUPS.slice(1).every((g) => g.collapsible)).toBe(true);
  });

  it('puts Assets right after Trust and keeps Templates off the rail', () => {
    const main = NAV_GROUPS[0]!.items.map((i) => i.label);
    expect(main).toEqual(['Home', 'Runs', 'Workflows', 'Agents', 'Trust', 'Assets']);
    const labels = NAV_GROUPS.flatMap((g) => g.items.map((i) => i.label));
    expect(labels).not.toContain('Templates');
    expect(labels).toHaveLength(16);
    // Templates still wears its hero icon.
    expect(navIconFor('/templates')).not.toBeNull();
  });

  it('lights a merged entry on the routes of its old pages', () => {
    const models = NAV_GROUPS.flatMap((g) => g.items).find((i) => i.label === 'Models')!;
    expect(isItemActive('/model-collections/abc', models)).toBe(true);
    const connections = NAV_GROUPS.flatMap((g) => g.items).find((i) => i.label === 'Connections')!;
    expect(isItemActive('/credentials/new', connections)).toBe(true);
    expect(isItemActive('/skills', connections)).toBe(false);
  });

  it('finds the foldable group holding a page, and none for the core loop', () => {
    expect(activeGroupLabel('/models')).toBe('Set up');
    expect(activeGroupLabel('/proposals')).toBe('Improve');
    expect(activeGroupLabel('/memories')).toBe('Library');
    expect(activeGroupLabel('/runs')).toBeNull();
    expect(activeGroupLabel('/settings')).toBeNull();
  });

  it('hides a line the caller lacks `requires` for, and an emptied group with it', () => {
    const gated = [
      {
        label: 'G',
        collapsible: true,
        items: [{ to: '/x', label: 'X', icon: NAV_GROUPS[0]!.items[0]!.icon, requires: 'a:b' }],
      },
    ];
    NAV_GROUPS.push(...gated);
    try {
      expect(visibleGroups(['a:b']).some((g) => g.label === 'G')).toBe(true);
      expect(visibleGroups([]).some((g) => g.label === 'G')).toBe(false);
      expect(visibleGroups(undefined).some((g) => g.label === 'G')).toBe(false);
      // Ungated lines are shown to everyone.
      expect(visibleGroups([]).map((g) => g.label)).toEqual(['Main', 'Library', 'Set up', 'Improve']);
    } finally {
      NAV_GROUPS.pop();
    }
  });
});
