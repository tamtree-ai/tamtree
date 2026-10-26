import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import type { PlanStep } from '../lib/flows';
import { newRunProgress, type NodeRunState, type RunProgress } from './run';
import { plannedMode, runChipTag, runModeBanner } from './run-mode';
import { RunModeBanner } from './RunModeBanner';

const done = (overrides: Partial<NodeRunState> = {}): NodeRunState => ({
  status: 'succeeded',
  outputRef: null,
  durationMs: 1,
  stepStatus: 'succeeded',
  error: null,
  startedAt: null,
  ...overrides,
});

function progress(nodes: Record<string, NodeRunState>, overrides: Partial<RunProgress> = {}): RunProgress {
  return { ...newRunProgress('run-1', 6, 0), nodes, ...overrides };
}

const SENDING = ['voice', 's3', 'yt'];
const plan = (steps: Array<Pick<PlanStep, 'node_id' | 'mode'> & Partial<PlanStep>>): PlanStep[] =>
  steps.map((step) => ({ node_type: 't', name: step.node_id, how: 'run', from_run_id: null, side_effecting: true, ...step }));

describe('plannedMode', () => {
  it('splits the run’s sends into live and everything else', () => {
    expect(
      plannedMode(plan([{ node_id: 'voice', mode: 'live' }, { node_id: 's3', mode: 'dry_run' }, { node_id: 'yt', mode: 'blocked' }])),
    ).toEqual({ live: ['voice'], dry: ['s3', 'yt'] });
    expect(plannedMode(null)).toBeNull();
  });
});

describe('runModeBanner while the run is going', () => {
  const going = progress({ topic: done() }, { status: 'running' });

  it('is a dry run when nothing is planned live', () => {
    expect(runModeBanner(going, SENDING, { live: [], dry: ['voice', 's3'] })).toEqual({
      tone: 'dry',
      text: 'Dry run · nothing is sent',
      dryNote: null,
      meta: 'step 2 of 6',
      running: true,
    });
  });

  it('counts what is sending and what stays dry', () => {
    expect(runModeBanner(going, SENDING, { live: ['voice', 's3'], dry: ['yt'] })).toMatchObject({
      tone: 'sending',
      text: 'Live · 2 sending',
      dryNote: '· 1 dry',
    });
    expect(runModeBanner(going, SENDING, { live: ['voice'], dry: [] })).toMatchObject({
      text: 'Live · sending for real',
    });
  });

  it('reads a run it did not start from its steps', () => {
    const elsewhere = progress({ voice: done({ dryRun: true }) }, { status: 'running' });
    expect(runModeBanner(elsewhere, SENDING, null)).toMatchObject({ tone: 'dry' });
  });

  it('says nothing for a run that touches nothing outside Tamtree', () => {
    expect(runModeBanner(going, [], { live: [], dry: [] })).toBeNull();
    expect(runModeBanner(null, SENDING)).toBeNull();
  });
});

describe('runModeBanner once the run has ended', () => {
  it('goes still and past tense', () => {
    const ended = progress({ topic: done(), voice: done({ dryRun: true }) }, { status: 'succeeded' });
    expect(runModeBanner(ended, SENDING)).toEqual({
      tone: 'dry',
      text: 'Dry run · nothing was sent',
      dryNote: null,
      meta: '2 steps',
      running: false,
    });
  });

  it('counts what was sent, and names where a failed run stopped', () => {
    const stopped = progress(
      { voice: done(), s3: done(), yt: done({ status: 'failed', stepStatus: 'failed' }) },
      { status: 'failed' },
    );
    expect(runModeBanner(stopped, SENDING)).toMatchObject({
      tone: 'sending',
      text: 'Live · 2 sent',
      meta: 'stopped at yt',
      running: false,
    });
  });

  it('does not call a live run that failed at its send a dry run', () => {
    const failed = progress({ voice: done({ status: 'failed', stepStatus: 'failed' }) }, { status: 'failed' });
    expect(runModeBanner(failed, SENDING)).toMatchObject({
      tone: 'sending',
      text: 'Live · nothing was sent',
      meta: 'stopped at voice',
    });
    const early = progress({ topic: done({ status: 'failed', stepStatus: 'failed' }) }, { status: 'failed' });
    expect(runModeBanner(early, SENDING, { live: ['voice'], dry: [] })).toMatchObject({
      text: 'Live · nothing was sent',
    });
  });
});

describe('runChipTag', () => {
  it('is Dry run, a mix, or nothing for an all-live run', () => {
    expect(runChipTag(progress({ voice: done({ dryRun: true }) }), SENDING)).toBe('Dry run');
    expect(runChipTag(progress({ voice: done(), s3: done({ dryRun: true }) }), SENDING)).toBe('1 sent · 1 dry');
    expect(runChipTag(progress({ voice: done() }), SENDING)).toBeNull();
  });
});

describe('RunModeBanner', () => {
  it('breathes while the run is going, in the run’s colour', () => {
    render(<RunModeBanner banner={{ tone: 'sending', text: 'Live · 2 sending', dryNote: '· 1 dry', meta: 'step 3 of 6', running: true }} />);
    const banner = screen.getByRole('status');
    expect(banner).toHaveTextContent('Live · 2 sending· 1 drystep 3 of 6');
    expect(banner.className).toContain('tamtree-banner-sending');
    expect(banner.querySelector('svg')!.getAttribute('class')).toContain('tamtree-sending-glow');
  });

  it('is still once the run has ended', () => {
    render(<RunModeBanner banner={{ tone: 'dry', text: 'Dry run · nothing was sent', dryNote: null, meta: '6 steps', running: false }} />);
    const banner = screen.getByRole('status');
    expect(banner.className).not.toContain('tamtree-banner');
    expect(banner.querySelector('svg')!.getAttribute('class')).not.toContain('glow');
  });
});
