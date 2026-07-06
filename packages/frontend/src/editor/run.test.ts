import { describe, expect, it } from 'vitest';

import { applyRunEvent, newRunProgress, type RunProgress } from './run';

const base = (): RunProgress => newRunProgress('run-1');

function play(events: unknown[]): RunProgress {
  return events.reduce<RunProgress>(applyRunEvent, base());
}

describe('applyRunEvent', () => {
  it('marks a node running on step_start', () => {
    const progress = play([{ event: 'step_start', step_id: 'greet' }]);
    expect(progress.nodes.greet).toMatchObject({ status: 'running', outputRef: null });
    expect(progress.status).toBe('running');
  });

  it('records status, ref and duration on step_complete', () => {
    const progress = play([
      { event: 'step_start', step_id: 'greet' },
      {
        event: 'step_complete',
        step_id: 'greet',
        status: 'succeeded',
        duration_ms: 12,
        output_ref: 'ws/w/runs/r/steps/greet/output.json',
      },
    ]);
    expect(progress.nodes.greet).toEqual({
      status: 'succeeded',
      outputRef: 'ws/w/runs/r/steps/greet/output.json',
      durationMs: 12,
      stepStatus: 'succeeded',
    });
  });

  it('maps a failed step to the failed ring', () => {
    const progress = play([
      { event: 'step_complete', step_id: 'x', status: 'failed', duration_ms: 3, output_ref: null },
    ]);
    expect(progress.nodes.x.status).toBe('failed');
  });

  it('run_complete finishes the run', () => {
    const progress = play([{ event: 'run_complete', status: 'succeeded' }]);
    expect(progress.status).toBe('succeeded');
  });

  it('run_failed carries the message', () => {
    const progress = play([
      { event: 'run_failed', error_code: 'node_failed', message: 'greet exploded' },
    ]);
    expect(progress.status).toBe('failed');
    expect(progress.error).toBe('greet exploded');
  });

  it('ignores unknown or malformed events', () => {
    const start = base();
    expect(applyRunEvent(start, { event: 'token', delta: 'hi' })).toBe(start);
    expect(applyRunEvent(start, null)).toBe(start);
    expect(applyRunEvent(start, 'garbage')).toBe(start);
  });

  it('a full run transcript lands every node terminal', () => {
    const progress = play([
      { event: 'step_start', step_id: 'start' },
      { event: 'step_complete', step_id: 'start', status: 'succeeded', duration_ms: 1, output_ref: 'a' },
      { event: 'step_start', step_id: 'greet' },
      { event: 'step_complete', step_id: 'greet', status: 'succeeded', duration_ms: 2, output_ref: 'b' },
      { event: 'run_complete', status: 'succeeded' },
    ]);
    expect(progress.status).toBe('succeeded');
    expect(Object.values(progress.nodes).map((node) => node.status)).toEqual([
      'succeeded',
      'succeeded',
    ]);
  });
});
