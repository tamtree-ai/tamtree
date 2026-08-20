import { describe, expect, it } from 'vitest';

import { runAnnouncement, type AnnouncedStep } from './run-announcement';

const step = (label: string, status: string): AnnouncedStep => ({ label, status });

describe('runAnnouncement', () => {
  it('opens every sentence with the badge’s own word', () => {
    // D-V1: one vocabulary. A live region saying "in progress" beside a badge
    // saying "Running" is two answers reaching the one reader who cannot
    // compare them.
    expect(runAnnouncement({ status: 'succeeded', steps: [] })).toMatch(/^Done\./);
    expect(runAnnouncement({ status: 'cancelled', steps: [] })).toMatch(/^Stopped\./);
    expect(runAnnouncement({ status: 'awaiting_human', steps: [] })).toMatch(/^Waiting for you\./);
  });

  it('names what is running now, and how much is behind it', () => {
    expect(
      runAnnouncement({
        status: 'running',
        steps: [step('Fetch orders', 'succeeded'), step('Enrich with AI', 'running')],
      }),
    ).toBe('Running Enrich with AI. 1 step finished so far.');
  });

  it('reads parallel steps as an English list', () => {
    expect(
      runAnnouncement({
        status: 'running',
        steps: [
          step('Fetch orders', 'succeeded'),
          step('Enrich with AI', 'running'),
          step('Score risk', 'running'),
        ],
      }),
    ).toBe('Running Enrich with AI and Score risk. 1 step finished so far.');
  });

  it('says so when a run is in flight with nothing started', () => {
    expect(runAnnouncement({ status: 'running', steps: [] })).toBe(
      'Running. No step has started yet.',
    );
    expect(runAnnouncement({ status: 'queued', steps: [] })).toBe('Queued. Nothing has started yet.');
  });

  it('announces the decision a parked run is asking for, not the step it parked on', () => {
    // The step's name says where it stopped; the prompt says what it wants.
    expect(
      runAnnouncement({
        status: 'awaiting_human',
        steps: [step('Approve the refund', 'running')],
        waitingFor: 'Approve this refund of $240?',
      }),
    ).toBe('Waiting for you. Approve this refund of $240? needs a decision.');
  });

  it('falls back to a sentence when the gate’s prompt never arrived', () => {
    // A crew's gate writes no `node_id`, so `pendingApproval` returns null over
    // a run whose status says it is parked. The reader still has to be told.
    expect(runAnnouncement({ status: 'awaiting_human', steps: [] })).toBe(
      'Waiting for you. This run needs a decision before it can carry on.',
    );
  });

  it('names where a run failed, and how far it got first', () => {
    expect(
      runAnnouncement({
        status: 'failed',
        steps: [
          step('Fetch orders', 'succeeded'),
          step('Enrich with AI', 'succeeded'),
          step('Publish', 'failed'),
        ],
      }),
    ).toBe('Failed at Publish. 2 steps finished first.');
  });

  it('drops the clause when the first step is the one that failed', () => {
    expect(runAnnouncement({ status: 'failed', steps: [step('Fetch orders', 'failed')] })).toBe(
      'Failed at Fetch orders.',
    );
  });

  it('does not claim a step failed when no row says one did', () => {
    // A run can be `failed` with no failed step row — the engine died before it
    // wrote one — and inventing a name for it would be worse than the word.
    expect(runAnnouncement({ status: 'failed', steps: [step('Fetch orders', 'succeeded')] })).toBe(
      'Failed.',
    );
  });

  it('counts only steps that stopped moving', () => {
    // `idle` and `queued` rows have not started and `running` has not finished;
    // counting them would announce progress the run has not made.
    expect(
      runAnnouncement({
        status: 'succeeded',
        steps: [
          step('a', 'succeeded'),
          step('b', 'skipped'),
          step('c', 'idle'),
          step('d', 'queued'),
        ],
      }),
    ).toBe('Done. 2 steps finished.');
  });

  it('says the word alone when there is nothing to count', () => {
    expect(runAnnouncement({ status: 'succeeded', steps: [] })).toBe('Done.');
    expect(runAnnouncement({ status: 'cancelled', steps: [] })).toBe('Stopped.');
  });

  it('counts what a stopped run got through', () => {
    expect(
      runAnnouncement({
        status: 'cancelled',
        steps: [step('a', 'succeeded'), step('b', 'cancelled')],
      }),
    ).toBe('Stopped. 2 steps finished before it stopped.');
  });

  it('falls back to the wire’s own word for a status nobody has named', () => {
    expect(runAnnouncement({ status: 'reticulating', steps: [] })).toBe('reticulating.');
  });
});
