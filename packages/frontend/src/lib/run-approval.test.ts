import { describe, expect, it } from 'vitest';

import type { RunEventOut } from './flows';
import { pendingApproval } from './run-approval';

const APPROVAL_EVENT: RunEventOut = {
  seq: 4,
  event: 'awaiting_human',
  member: null,
  iteration: null,
  step_id: 'gate',
  created_at: '2026-07-06T10:00:02',
  payload: {
    event: 'awaiting_human',
    kind: 'approval',
    prompt: 'Refund 40?',
    payload: {
      node_id: 'gate',
      step_id: 'gate',
      message: 'Refunds go out tonight.',
      items_count: 3,
    },
  },
};

describe('pendingApproval', () => {
  const run = (status: string) => ({ status });

  it('is nothing at all unless the run is actually parked', () => {
    expect(pendingApproval(run('running'), [APPROVAL_EVENT])).toBeNull();
    expect(pendingApproval(run('succeeded'), [APPROVAL_EVENT])).toBeNull();
  });

  it('reads the gate off the last approval frame', () => {
    const second: RunEventOut = {
      ...APPROVAL_EVENT,
      seq: 9,
      payload: {
        ...APPROVAL_EVENT.payload,
        prompt: 'And the second one?',
        payload: { node_id: 'gate2', step_id: 'gate2', message: '' },
      },
    };
    // A flow with two gates parks on each in turn — the latest is the open one.
    expect(pendingApproval(run('awaiting_human'), [APPROVAL_EVENT, second])).toEqual({
      nodeId: 'gate2',
      title: 'And the second one?',
      message: '',
      stepId: 'gate2',
      itemsCount: null,
    });
  });

  it('ignores a crew’s gate, which is answered through its conversation', () => {
    const crewFrame: RunEventOut = {
      ...APPROVAL_EVENT,
      payload: { ...APPROVAL_EVENT.payload, payload: { tool: 'deploy' } },
    };
    expect(pendingApproval(run('awaiting_human'), [crewFrame])).toBeNull();
  });

  it('keeps the fields that let a caller act on the gate', () => {
    // `step_id` is what selects the gate's row in a tree and its tile on a
    // canvas; `items_count` is what makes one item and four hundred read as
    // the different decisions they are. Both were discarded before extraction.
    expect(pendingApproval(run('awaiting_human'), [APPROVAL_EVENT])).toEqual({
      nodeId: 'gate',
      title: 'Refund 40?',
      message: 'Refunds go out tonight.',
      stepId: 'gate',
      itemsCount: 3,
    });
  });

  it('falls back to the node id when the engine sent no step id', () => {
    const bare: RunEventOut = {
      ...APPROVAL_EVENT,
      payload: { ...APPROVAL_EVENT.payload, payload: { node_id: 'gate', message: '' } },
    };
    expect(pendingApproval(run('awaiting_human'), [bare])).toMatchObject({
      stepId: 'gate',
      itemsCount: null,
    });
  });
});
