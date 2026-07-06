import { describe, expect, it } from 'vitest';

import { formatDuration, formatTimestamp, relativeTime, runDurationMs } from './format';

const NOW = new Date('2026-07-06T18:00:00');

describe('relativeTime', () => {
  it('walks the ladder from "just now" to a date', () => {
    expect(relativeTime('2026-07-06T17:59:30', NOW.getTime())).toBe('just now');
    expect(relativeTime('2026-07-06T17:45:00', NOW.getTime())).toBe('15 min ago');
    expect(relativeTime('2026-07-06T13:00:00', NOW.getTime())).toBe('5 h ago');
    expect(relativeTime('2026-06-01T18:00:00', NOW.getTime())).toMatch(/2026|6\/1|01/);
  });
});

describe('formatTimestamp', () => {
  it('labels today and yesterday in plain language', () => {
    expect(formatTimestamp('2026-07-06T06:42:00', NOW)).toMatch(/^Today /);
    expect(formatTimestamp('2026-07-05T16:20:00', NOW)).toMatch(/^Yesterday /);
    expect(formatTimestamp('2026-07-01T09:00:00', NOW)).not.toMatch(/Today|Yesterday/);
  });
});

describe('formatDuration', () => {
  it('matches the demo vocabulary at every scale', () => {
    expect(formatDuration(null)).toBe('—');
    expect(formatDuration(400)).toBe('0.4 s');
    expect(formatDuration(1800)).toBe('1.8 s');
    expect(formatDuration(42_000)).toBe('42 s');
    expect(formatDuration(124_000)).toBe('2 m 04 s');
    expect(formatDuration(59_800)).toBe('1 m 00 s'); // rounds up, never "60 s"
  });
});

describe('runDurationMs', () => {
  it('spans start → finish, or start → now while live', () => {
    expect(runDurationMs({ started_at: null, completed_at: null })).toBeNull();
    expect(
      runDurationMs({ started_at: '2026-07-06T17:59:00', completed_at: '2026-07-06T17:59:42' }),
    ).toBe(42_000);
    expect(
      runDurationMs({ started_at: '2026-07-06T17:59:00', completed_at: null }, NOW.getTime()),
    ).toBe(60_000);
  });
});
