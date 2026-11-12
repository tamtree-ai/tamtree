import { describe, expect, it } from 'vitest';

import { modeChipText } from './ModeChip';

describe('modeChipText', () => {
  it('names a run’s data and what the run executed', () => {
    expect(modeChipText({ kind: 'run-data', runLabel: 'Run #e8f61d', version: 'v2' })).toBe('Run #e8f61d data · ran v2');
    expect(modeChipText({ kind: 'run-data', runLabel: 'Run #e8f61d', version: '' })).toBe('Run #e8f61d data');
  });

  it('marks a viewed run and a viewed version read-only', () => {
    expect(modeChipText({ kind: 'run-view', runLabel: 'Run #e8f61d', version: 'draft' })).toBe(
      'Run #e8f61d · ran draft · read-only',
    );
    expect(
      modeChipText({ kind: 'version-view', version: 3, publishedAt: null, publishedBy: 'Alice' }),
    ).toBe('v3 · read-only');
    expect(
      modeChipText({ kind: 'version-view', version: 3, publishedAt: '2026-10-12T09:00:00Z', publishedBy: null }),
    ).toMatch(/^v3 · published .*12.* · read-only$/);
  });
});
