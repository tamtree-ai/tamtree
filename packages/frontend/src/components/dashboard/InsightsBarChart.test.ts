import { describe, expect, it } from 'vitest';

import { axisScale, stepDecimals } from './InsightsBarChart';

describe('axisScale', () => {
  it('picks a round step under a dollar, so ticks never round to repeats', () => {
    // A $0.92 week: thirds of max × 1.15 used to put ticks at $0.35 and $0.71.
    const { step, max } = axisScale(0.92);
    expect(step).toBeCloseTo(0.4);
    expect(max).toBeCloseTo(1.2);
    expect(axisScale(0.12).step).toBeCloseTo(0.05);
  });

  it('keeps headroom over the tallest bar without wasting half the plot', () => {
    const { step, max } = axisScale(30);
    expect(step).toBe(15);
    expect(max).toBe(45);
  });

  it('never steps a count axis by a fraction', () => {
    expect(axisScale(1, true)).toEqual({ step: 1, max: 3 });
    expect(axisScale(0, true)).toEqual({ step: 1, max: 3 });
  });

  it('draws an empty chart on a sane scale', () => {
    expect(axisScale(0).max).toBeGreaterThan(0);
  });
});

describe('stepDecimals', () => {
  it('gives each tick enough decimals to differ from its neighbours', () => {
    expect(stepDecimals(20)).toBe(0);
    expect(stepDecimals(2.5)).toBe(1);
    expect(stepDecimals(0.05)).toBe(2);
    expect(stepDecimals(0.015)).toBe(3);
  });
});
