import { describe, expect, it } from 'vitest';

import { runAffordance } from './run-affordance';

describe('runAffordance', () => {
  it('gives a pipeline a Test run control', () => {
    const affordance = runAffordance('pipeline');
    expect(affordance.kind).toBe('test_run');
    expect(affordance.label).toContain('Test run');
    expect(affordance.enabled).toBe(true);
  });

  it('gives a crew a Test chat control instead — never a test run', () => {
    const affordance = runAffordance('crew');
    expect(affordance.kind).toBe('test_chat');
    expect(affordance.label).toContain('Test chat');
    expect(affordance.enabled).toBe(true);
  });

  it('disables a pipeline Test run while a run is pending or in flight', () => {
    expect(runAffordance('pipeline', { pending: true }).enabled).toBe(false);
    expect(runAffordance('pipeline', { running: true }).enabled).toBe(false);
  });

  it('keeps a crew Test chat enabled regardless of run state', () => {
    // The state only describes a pipeline test run; a crew never fires one, so
    // focusing its chat input is always available.
    expect(runAffordance('crew', { running: true, pending: true }).enabled).toBe(true);
  });
});
