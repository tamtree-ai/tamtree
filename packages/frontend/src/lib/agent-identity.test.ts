import { describe, expect, it } from 'vitest';

import { agentHue, agentIdentityClasses } from './agent-identity';

// Deterministic hex generator (mulberry32) — no crypto dependency, just
// needs to produce 100 distinct uuid7-shaped strings for the distribution
// check below, reproducibly across runs.
function mulberry32(seed: number) {
  let state = seed;
  return () => {
    state |= 0;
    state = (state + 0x6d2b79f5) | 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function uuid7Like(rand: () => number): string {
  const hex = () => Math.floor(rand() * 16).toString(16);
  const group = (n: number) => Array.from({ length: n }, hex).join('');
  return `${group(8)}-${group(4)}-7${group(3)}-8${group(3)}-${group(12)}`;
}

describe('agentHue', () => {
  it('is stable for the same id across repeated calls', () => {
    const id = '019fb68e-03ad-72a1-be45-c85466d5c87a';
    const first = agentHue(id);
    for (let i = 0; i < 10; i++) {
      expect(agentHue(id)).toBe(first);
    }
  });

  it('always returns a bucket in [0, 11]', () => {
    const rand = mulberry32(42);
    for (let i = 0; i < 100; i++) {
      const hue = agentHue(uuid7Like(rand));
      expect(hue).toBeGreaterThanOrEqual(0);
      expect(hue).toBeLessThanOrEqual(11);
      expect(Number.isInteger(hue)).toBe(true);
    }
  });

  it('spreads 100 uuid7-shaped ids across at least 10 of the 12 buckets', () => {
    const rand = mulberry32(7);
    const seen = new Set<number>();
    for (let i = 0; i < 100; i++) {
      seen.add(agentHue(uuid7Like(rand)));
    }
    expect(seen.size).toBeGreaterThanOrEqual(10);
  });
});

describe('agentIdentityClasses', () => {
  it('returns the bg/text class pair matching the id’s bucket', () => {
    const id = '019fb68e-03ad-72a1-be45-c85466d5c87a';
    const bucket = agentHue(id);
    expect(agentIdentityClasses(id)).toEqual({
      bg: `bg-identity-${bucket}-soft`,
      text: `text-identity-${bucket}-ink`,
      border: `border-identity-${bucket}-ink/35`,
    });
  });
});
