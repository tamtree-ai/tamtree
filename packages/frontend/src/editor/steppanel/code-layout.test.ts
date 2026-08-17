import { describe, expect, it } from 'vitest';

import {
  CODE_DEFAULT_PX,
  CODE_MAX_PX,
  CODE_MIN_PX,
  SPLIT_DEFAULT_PCT,
  SPLIT_MAX_PCT,
  SPLIT_MIN_PCT,
  clampCodeHeight,
  clampSplit,
  codeHeightFromDrag,
  splitFromDrag,
} from './code-layout';

describe('clampCodeHeight', () => {
  it('holds the drag bounds', () => {
    expect(clampCodeHeight(40)).toBe(CODE_MIN_PX);
    expect(clampCodeHeight(9000)).toBe(CODE_MAX_PX);
    expect(clampCodeHeight(300)).toBe(300);
  });

  it('falls back on a value that is not a number', () => {
    // The guard on what comes back from storage: a corrupt key must open an
    // editor, not a zero-height one.
    expect(clampCodeHeight(Number.NaN)).toBe(CODE_DEFAULT_PX);
  });
});

describe('codeHeightFromDrag', () => {
  it('grows downward — the grip is on the bottom edge', () => {
    // The opposite of the run drawer's top-edge grip, which is why the two do
    // not share a helper.
    expect(codeHeightFromDrag(240, 500, 560)).toBe(300);
    expect(codeHeightFromDrag(240, 500, 440)).toBe(180);
  });

  it('clamps at the ends of a long drag', () => {
    expect(codeHeightFromDrag(240, 500, 5000)).toBe(CODE_MAX_PX);
    expect(codeHeightFromDrag(240, 500, -5000)).toBe(CODE_MIN_PX);
  });
});

describe('clampSplit', () => {
  it('keeps both columns readable', () => {
    expect(clampSplit(5)).toBe(SPLIT_MIN_PCT);
    expect(clampSplit(95)).toBe(SPLIT_MAX_PCT);
    expect(clampSplit(50)).toBe(50);
    expect(clampSplit(Number.NaN)).toBe(SPLIT_DEFAULT_PCT);
  });
});

describe('splitFromDrag', () => {
  it('is a percentage of the container, not of the window', () => {
    // A workspace mounted against the editor grid does not start at x=0, and a
    // divider that ignored that would jump on the first move.
    expect(splitFromDrag(700, 200, 1000)).toBe(50);
    expect(splitFromDrag(500, 0, 1000)).toBe(50);
  });

  it('survives a zero-width container', () => {
    // Which is what it is on the render before layout has happened.
    expect(splitFromDrag(100, 0, 0)).toBe(SPLIT_DEFAULT_PCT);
  });
});
