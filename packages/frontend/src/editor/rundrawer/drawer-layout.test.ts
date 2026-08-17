import { describe, expect, it } from 'vitest';

import {
  DRAWER_COLLAPSED_PX,
  DRAWER_DEFAULT_PX,
  DRAWER_MIN_PX,
  clampDrawerHeight,
  drawerMaxPx,
  drawerRowHeight,
  heightFromDrag,
  isOverlayMode,
  toggleExpanded,
} from './drawer-layout';

describe('clampDrawerHeight', () => {
  it('pulls a height from a taller window down to what fits this one', () => {
    // A remembered height must still open *something* — refusing it outright
    // would leave the drawer stuck for anyone who changed monitors.
    expect(clampDrawerHeight(900, 800)).toBe(drawerMaxPx(800));
  });

  it('floors a drag that has become a collapse', () => {
    expect(clampDrawerHeight(20, 900)).toBe(DRAWER_MIN_PX);
  });

  it('falls back to the default rather than propagating a bad number', () => {
    expect(clampDrawerHeight(Number.NaN, 900)).toBe(DRAWER_DEFAULT_PX);
  });

  it('keeps the floor even on a window shorter than the ceiling', () => {
    // 75% of a very short window is below the floor, and a clamp whose max is
    // under its min accepts nothing at all.
    expect(clampDrawerHeight(200, 100)).toBe(DRAWER_MIN_PX);
  });
});

describe('heightFromDrag', () => {
  it('grows the drawer when the top edge is dragged up', () => {
    // The grip is at the top, so up is taller. Getting this backwards is the
    // classic bottom-drawer resize bug.
    expect(heightFromDrag(270, 500, 420)).toBe(350);
    expect(heightFromDrag(270, 500, 560)).toBe(210);
  });
});

describe('drawerRowHeight', () => {
  it('gives the column a header-sized stub for every mode but docked', () => {
    expect(drawerRowHeight('docked', 300)).toBe(300);
    expect(drawerRowHeight('collapsed', 300)).toBe(DRAWER_COLLAPSED_PX);
    // Expanded is mounted over the editor, not in the column — the stub is what
    // stops the canvas reflowing on the way in and back again on the way out.
    expect(drawerRowHeight('expanded', 300)).toBe(DRAWER_COLLAPSED_PX);
  });
});

describe('mode transitions', () => {
  it('expands from anywhere and restores to docked', () => {
    expect(toggleExpanded('docked')).toBe('expanded');
    // Collapsed expands rather than merely docking: the key means "show me
    // this", so it shows it.
    expect(toggleExpanded('collapsed')).toBe('expanded');
    expect(toggleExpanded('expanded')).toBe('docked');
  });

  it('treats only expanded as an overlay of the editor', () => {
    expect(isOverlayMode('expanded')).toBe(true);
    expect(isOverlayMode('docked')).toBe(false);
    expect(isOverlayMode('collapsed')).toBe(false);
  });
});
