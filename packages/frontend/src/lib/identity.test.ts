import { describe, expect, it } from 'vitest';

import { hue, identityClasses, monogram } from './identity';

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

describe('hue', () => {
  it('is stable for the same id across repeated calls', () => {
    const id = '019fb68e-03ad-72a1-be45-c85466d5c87a';
    const first = hue(id);
    for (let i = 0; i < 10; i++) {
      expect(hue(id)).toBe(first);
    }
  });

  it('always returns a bucket in [0, 11]', () => {
    const rand = mulberry32(42);
    for (let i = 0; i < 100; i++) {
      const bucket = hue(uuid7Like(rand));
      expect(bucket).toBeGreaterThanOrEqual(0);
      expect(bucket).toBeLessThanOrEqual(11);
      expect(Number.isInteger(bucket)).toBe(true);
    }
  });

  it('spreads 100 uuid7-shaped ids across at least 10 of the 12 buckets', () => {
    const rand = mulberry32(7);
    const seen = new Set<number>();
    for (let i = 0; i < 100; i++) {
      seen.add(hue(uuid7Like(rand)));
    }
    expect(seen.size).toBeGreaterThanOrEqual(10);
  });
});

describe('identityClasses', () => {
  it('returns the bg/text/border class triple matching the id’s bucket', () => {
    const id = '019fb68e-03ad-72a1-be45-c85466d5c87a';
    const bucket = hue(id);
    expect(identityClasses(id)).toEqual({
      bg: `bg-identity-${bucket}-soft`,
      text: `text-identity-${bucket}-ink`,
      border: `border-identity-${bucket}-ink/35`,
    });
  });
});

describe('monogram', () => {
  it('takes the first letter of each of the first two words', () => {
    expect(monogram('refund agent')).toBe('RA');
  });

  it('skips a separator word: "Tests · bench" is TB, not T·', () => {
    expect(monogram('Tests · bench B10')).toBe('TB');
    expect(monogram('· ·')).toBe('··');
  });

  it('skips a word\'s leading punctuation: "FakeModel (dev)" is FD, not F(', () => {
    expect(monogram('FakeModel (dev)')).toBe('FD');
    expect(monogram('"Quoted" name')).toBe('QN');
  });

  it('takes the first two graphemes of a single word', () => {
    expect(monogram('Refundbot')).toBe('RE');
  });

  it('ignores punctuation as a word boundary only via whitespace splitting', () => {
    expect(monogram('Ops, Inc.')).toBe('OI');
  });

  it('does not tear a surrogate-pair emoji in half', () => {
    expect(monogram('🤖 Support bot')).toBe('🤖S');
  });

  it('segments multi-byte scripts by grapheme, not UTF-16 code unit', () => {
    expect(monogram('日本語エージェント')).toBe('日本');
  });

  it('falls back to the single available grapheme', () => {
    expect(monogram('🤖')).toBe('🤖');
  });

  it('returns "?" for a blank label', () => {
    expect(monogram('   ')).toBe('?');
  });
});
