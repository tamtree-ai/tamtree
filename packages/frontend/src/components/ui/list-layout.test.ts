import { describe, expect, it } from 'vitest';

import { DETAIL_PAGE_WRAPPER } from './detail-layout';
import { LIST_PAGE_FRAME } from './list-layout';

/** `max-w-[1280px]` → 1280. */
function cap(classes: string): number {
  const match = /max-w-\[(\d+)px\]/.exec(classes);
  if (!match) throw new Error(`no max-w in: ${classes}`);
  return Number(match[1]);
}

/** `p-8` → 32px a side. */
function padding(classes: string): number {
  const match = /\bp-(\d+)\b/.exec(classes);
  return match ? Number(match[1]) * 4 : 0;
}

describe('the listing frame', () => {
  it('centres itself, so the cap is a measure and not a left margin', () => {
    expect(LIST_PAGE_FRAME).toContain('mx-auto');
  });

  it('lands its content box on the width a detail page gets', () => {
    // The listing frame is one element carrying both the padding and the cap,
    // where a detail page uses a `p-8` frame with a capped wrapper inside it.
    // Under `box-sizing: border-box` those agree only if the listing's cap
    // carries the gutters too — this is the arithmetic that says so, and the
    // reason the number is 1344 rather than a rounder one.
    expect(cap(LIST_PAGE_FRAME) - 2 * padding(LIST_PAGE_FRAME)).toBe(cap(DETAIL_PAGE_WRAPPER));
  });
});
