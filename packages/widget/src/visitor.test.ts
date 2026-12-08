// @vitest-environment jsdom
import { afterEach, describe, expect, it } from 'vitest';
import { loadVisitorId, saveVisitorId } from './visitor';

afterEach(() => {
  window.localStorage.clear();
});

describe('visitor id persistence', () => {
  it('returns null before any visit', () => {
    expect(loadVisitorId('w-1')).toBeNull();
  });

  it('round-trips a saved id, scoped per widget', () => {
    saveVisitorId('w-1', 'visitor-abc');
    expect(loadVisitorId('w-1')).toBe('visitor-abc');
    expect(loadVisitorId('w-2')).toBeNull();
  });
});
