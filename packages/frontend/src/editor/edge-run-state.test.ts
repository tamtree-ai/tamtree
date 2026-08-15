import { describe, expect, it } from 'vitest';

import { edgePortLabel, edgeRunState } from './edge-run-state';
import type { NodeRunState } from './run';
import type { RunStatus } from './types';

const state = (status: RunStatus): NodeRunState => ({
  status,
  outputRef: null,
  durationMs: null,
  stepStatus: null,
  error: null,
  startedAt: null,
});

const edge = { source: 'a', target: 'b' };

describe('edgeRunState', () => {
  it('is idle when no run is in flight', () => {
    expect(edgeRunState(edge, undefined)).toBe('idle');
    expect(edgeRunState(edge, {})).toBe('idle');
  });

  it('flows into the step running right now', () => {
    expect(edgeRunState(edge, { a: state('succeeded'), b: state('running') })).toBe('flowing');
    // Even before the source has reported — the run is clearly here.
    expect(edgeRunState(edge, { b: state('running') })).toBe('flowing');
  });

  it('is done once the source succeeded and the target started', () => {
    expect(edgeRunState(edge, { a: state('succeeded'), b: state('succeeded') })).toBe('done');
    expect(edgeRunState(edge, { a: state('succeeded'), b: state('failed') })).toBe('done');
  });

  /* The half that makes a branch honest. A finished source proves nothing
     about *this* edge: an If has two outputs and data went down exactly one.
     Only the target having started proves data came this way. */
  it('dims the branch not taken', () => {
    expect(edgeRunState(edge, { a: state('succeeded') })).toBe('untaken');
  });

  /* If the source failed, nothing downstream was ever going to run — dimming
     the edge would blame it for a decision that was never made. */
  it('does not dim downstream of a failure', () => {
    expect(edgeRunState(edge, { a: state('failed') })).toBe('idle');
  });

  it('claims nothing while the source is still running', () => {
    expect(edgeRunState(edge, { a: state('running') })).toBe('idle');
  });
});

describe('edgePortLabel', () => {
  /* `main` is the default and naming it on every edge is noise; anything else
     is a real routing choice and belongs on the canvas. */
  it('names a non-default port and stays quiet about main', () => {
    expect(edgePortLabel('out-true')).toBe('true');
    expect(edgePortLabel('out-failed')).toBe('failed');
    expect(edgePortLabel('out-main')).toBeUndefined();
    expect(edgePortLabel(null)).toBeUndefined();
    expect(edgePortLabel(undefined)).toBeUndefined();
  });

  it('handles a handle that carries no prefix', () => {
    expect(edgePortLabel('true')).toBe('true');
    expect(edgePortLabel('main')).toBeUndefined();
  });
});
