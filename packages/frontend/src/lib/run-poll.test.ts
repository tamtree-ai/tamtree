import { describe, expect, it } from 'vitest';

import { RUN_POLL_MAX_MS, RUN_POLL_MS, RUN_POLL_QUIET_MS, runPollInterval } from './run-poll';

describe('runPollInterval', () => {
  it('does not poll a settled list', () => {
    expect(runPollInterval({}, { moving: false, pages: 1, signature: 'a' })).toBe(false);
  });

  it('polls one page every two seconds and slows down as pages load', () => {
    expect(runPollInterval({}, { moving: true, pages: 1, signature: 'a' })).toBe(RUN_POLL_MS);
    expect(runPollInterval({}, { moving: true, pages: 3, signature: 'a' })).toBe(3 * RUN_POLL_MS);
    expect(runPollInterval({}, { moving: true, pages: 40, signature: 'a' })).toBe(RUN_POLL_MAX_MS);
  });

  it('stops once nothing has changed for the quiet period, and resumes on a change', () => {
    const query = {};
    const t0 = 1_000_000;
    expect(runPollInterval(query, { moving: true, pages: 1, signature: 'stuck', now: t0 })).toBe(RUN_POLL_MS);
    expect(
      runPollInterval(query, { moving: true, pages: 1, signature: 'stuck', now: t0 + RUN_POLL_QUIET_MS - 1 }),
    ).toBe(RUN_POLL_MS);
    expect(
      runPollInterval(query, { moving: true, pages: 1, signature: 'stuck', now: t0 + RUN_POLL_QUIET_MS }),
    ).toBe(false);
    expect(
      runPollInterval(query, { moving: true, pages: 1, signature: 'moved', now: t0 + RUN_POLL_QUIET_MS + 5 }),
    ).toBe(RUN_POLL_MS);
  });
});
