import { describe, expect, it } from 'vitest';

import {
  canRedo,
  canUndo,
  HISTORY_CAP,
  historyReducer,
  initHistory,
  type HistoryState,
} from './history';
import { applyMemberEdit, memberNodeId } from './members-projection';
import { DEFAULT_NODE_SETTINGS, type FlowDefinition, type NodeInstance } from './types';

/** A minimal but distinct draft, tagged by a marker on the first node's params
 *  so snapshots compare unequal. */
function draft(marker: string): FlowDefinition {
  return {
    api_version: 'tamtree.dev/v1',
    flow_type: 'pipeline',
    nodes: [
      { id: 'a', type: 'tamtree.set', position: [0, 0], params: { marker } },
    ],
    connections: [],
    nodes_in_order: ['a'],
  } as unknown as FlowDefinition;
}

function commit(state: HistoryState, marker: string): HistoryState {
  return historyReducer(state, { type: 'commit', definition: draft(marker) });
}

describe('history reducer', () => {
  it('starts empty with the initial draft as the present', () => {
    const state = initHistory(draft('start'));
    expect(canUndo(state)).toBe(false);
    expect(canRedo(state)).toBe(false);
    expect(state.present).toEqual(draft('start'));
  });

  it('pushes the previous present on commit and clears redo', () => {
    let state = initHistory(draft('v0'));
    state = commit(state, 'v1');
    expect(canUndo(state)).toBe(true);
    expect(state.past.at(-1)).toEqual(draft('v0'));
    expect(state.present).toEqual(draft('v1'));
    expect(state.future).toEqual([]);
  });

  it('is a no-op when a commit matches the current present (coalesce/dedup)', () => {
    let state = initHistory(draft('same'));
    state = commit(state, 'same');
    expect(state.past).toEqual([]);
    expect(canUndo(state)).toBe(false);
  });

  it('undo restores the previous present and enables redo', () => {
    let state = initHistory(draft('v0'));
    state = commit(state, 'v1');
    state = historyReducer(state, { type: 'undo' });
    expect(state.present).toEqual(draft('v0'));
    expect(canUndo(state)).toBe(false);
    expect(canRedo(state)).toBe(true);
    expect(state.future.at(0)).toEqual(draft('v1'));
  });

  it('redo re-applies the undone present', () => {
    let state = initHistory(draft('v0'));
    state = commit(state, 'v1');
    state = historyReducer(state, { type: 'undo' });
    state = historyReducer(state, { type: 'redo' });
    expect(state.present).toEqual(draft('v1'));
    expect(canRedo(state)).toBe(false);
    expect(canUndo(state)).toBe(true);
  });

  it('a fresh commit after an undo discards the redo branch', () => {
    let state = initHistory(draft('v0'));
    state = commit(state, 'v1');
    state = historyReducer(state, { type: 'undo' });
    expect(canRedo(state)).toBe(true);
    state = commit(state, 'v2');
    expect(state.future).toEqual([]);
    expect(state.present).toEqual(draft('v2'));
  });

  it('undo/redo on an empty stack is a no-op', () => {
    const state = initHistory(draft('only'));
    expect(historyReducer(state, { type: 'undo' })).toBe(state);
    expect(historyReducer(state, { type: 'redo' })).toBe(state);
  });

  it('caps the past at HISTORY_CAP, dropping the oldest entries', () => {
    let state = initHistory(draft('v0'));
    for (let i = 1; i <= HISTORY_CAP + 20; i += 1) state = commit(state, `v${i}`);
    expect(state.past).toHaveLength(HISTORY_CAP);
    // The oldest surviving entry is v20 (v0…v19 were dropped).
    expect(state.past.at(0)).toEqual(draft('v20'));
    expect(state.present).toEqual(draft(`v${HISTORY_CAP + 20}`));
  });

  it('reset clears both stacks and installs the new draft (invalidation)', () => {
    let state = initHistory(draft('v0'));
    state = commit(state, 'v1');
    state = commit(state, 'v2');
    state = historyReducer(state, { type: 'reset', definition: draft('loaded') });
    expect(canUndo(state)).toBe(false);
    expect(canRedo(state)).toBe(false);
    expect(state.present).toEqual(draft('loaded'));
  });
});

/** Task 2.2: a crew member edit reaches history as one Agent-node param change
 *  (the canvas commits the reserialized draft once per edit). This exercises
 *  the same composition the FlowCanvas commit path uses — `applyMemberEdit`
 *  produces the new Agent node, the draft carries its `params.members`, and the
 *  reducer treats it as a single undoable entry. */
describe('member edit through the history commit cycle', () => {
  const agentInstance = (members: unknown): NodeInstance => ({
    id: 'agent_1',
    type: 'tamtree.agent',
    type_version: 1,
    params: { agent_id: 'ag_1', members },
    position: [0, 0],
    settings: { ...DEFAULT_NODE_SETTINGS },
    credentials: {},
  });
  const crewDraft = (agent: NodeInstance): FlowDefinition => ({
    api_version: 'tamtree.dev/v1',
    flow_type: 'crew',
    nodes: [agent],
    connections: [],
    nodes_in_order: ['agent_1'],
  });

  it('is one history entry, and undo restores the previous members JSON', () => {
    const original = [{ name: 'Researcher' }, { name: 'Writer' }];
    const before = agentInstance(original);
    let state = initHistory(crewDraft(before));

    // Rename the second member (what the inspector commits on blur).
    const after = applyMemberEdit(before, memberNodeId('agent_1', 1), { name: 'Editor' });
    state = historyReducer(state, { type: 'commit', definition: crewDraft(after) });

    // Exactly one undoable entry — not one per keystroke.
    expect(state.past).toHaveLength(1);
    expect((state.present.nodes[0].params.members as { name: string }[])[1].name).toBe('Editor');

    state = historyReducer(state, { type: 'undo' });
    expect(state.present.nodes[0].params.members).toEqual(original);
    // Byte-identical restore (untouched member preserved).
    expect(JSON.stringify(state.present.nodes[0].params.members)).toBe(JSON.stringify(original));
  });

  it('only the edited member changes; the sibling entry is untouched', () => {
    const sibling = { name: 'Researcher', description: 'keep me', extra: 1 };
    const before = agentInstance([sibling, { name: 'Writer' }]);
    const after = applyMemberEdit(before, memberNodeId('agent_1', 1), { name: 'Editor' });
    expect((after.params.members as unknown[])[0]).toBe(sibling);
  });
});
