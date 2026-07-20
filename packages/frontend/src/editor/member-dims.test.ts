import type { NodeChange } from '@xyflow/react';
import { describe, expect, it } from 'vitest';

import type { CanvasNode } from './convert';
import { mergeMemberDims, partitionMemberChanges, type MemberDims } from './member-dims';

type Change = NodeChange<CanvasNode>;

describe('partitionMemberChanges', () => {
  it('forwards real-node changes untouched and captures no member dims', () => {
    const changes: Change[] = [
      { id: 'http_1', type: 'dimensions', dimensions: { width: 200, height: 80 } },
      { id: 'http_1', type: 'position', position: { x: 10, y: 20 } },
      { id: 'agent_1', type: 'select', selected: true },
    ];
    const { realChanges, memberDims } = partitionMemberChanges(changes);
    expect(realChanges).toEqual(changes);
    expect(memberDims).toEqual({});
  });

  it('diverts a synthetic member node dimensions change into the side map', () => {
    const changes: Change[] = [
      { id: 'agent_1', type: 'dimensions', dimensions: { width: 200, height: 80 } },
      { id: 'member:agent_1:0', type: 'dimensions', dimensions: { width: 180, height: 92 } },
    ];
    const { realChanges, memberDims } = partitionMemberChanges(changes);
    expect(realChanges).toEqual([changes[0]]);
    expect(memberDims).toEqual({ 'member:agent_1:0': { width: 180, height: 92 } });
  });

  it('drops synthetic changes that belong to no state (position, remove)', () => {
    const changes: Change[] = [
      { id: 'member:agent_1:1', type: 'position', position: { x: 1, y: 2 } },
      { id: 'member:agent_1:0', type: 'remove' },
    ];
    const { realChanges, memberDims, memberSelection } = partitionMemberChanges(changes);
    expect(realChanges).toEqual([]);
    expect(memberDims).toEqual({});
    expect(memberSelection).toBeNull();
  });

  /* The 2026-07-20 defect: a member's `select` change used to be dropped here.
     Its `selected` flag is stamped by the canvas from `selectedId`, and
     `selectedId` was only ever set from `onSelectionChange` — which React Flow
     fires off that same flag. Dropping the change closed the loop with the flag
     stuck false, so a member node could never be selected and its inspector was
     unreachable in a real browser (jsdom can't click a React Flow node, U27). */
  it('diverts a member select so the canvas can own selection', () => {
    const changes: Change[] = [{ id: 'member:agent_1:0', type: 'select', selected: true }];
    const { realChanges, memberSelection } = partitionMemberChanges(changes);
    expect(realChanges).toEqual([]);
    expect(memberSelection).toEqual({ id: 'member:agent_1:0', selected: true });
  });

  it('reports a deselect too, so clicking away clears the inspector', () => {
    const changes: Change[] = [{ id: 'member:agent_1:0', type: 'select', selected: false }];
    expect(partitionMemberChanges(changes).memberSelection).toEqual({
      id: 'member:agent_1:0',
      selected: false,
    });
  });

  /* Moving the selection emits a deselect for the old node and a select for the
     new one in ONE batch; the last is what the user clicked. */
  it('takes the last selection change when a click moves the selection', () => {
    const changes: Change[] = [
      { id: 'member:agent_1:0', type: 'select', selected: false },
      { id: 'member:agent_1:1', type: 'select', selected: true },
    ];
    expect(partitionMemberChanges(changes).memberSelection).toEqual({
      id: 'member:agent_1:1',
      selected: true,
    });
  });

  it('leaves a real node select to useNodesState', () => {
    const changes: Change[] = [{ id: 'agent_1', type: 'select', selected: true }];
    const { realChanges, memberSelection } = partitionMemberChanges(changes);
    expect(realChanges).toEqual(changes);
    expect(memberSelection).toBeNull();
  });

  it('ignores a synthetic dimensions change with no dimensions payload', () => {
    const changes: Change[] = [
      { id: 'member:agent_1:0', type: 'dimensions', resizing: true },
    ];
    const { realChanges, memberDims } = partitionMemberChanges(changes);
    expect(realChanges).toEqual([]);
    expect(memberDims).toEqual({});
  });
});

describe('mergeMemberDims', () => {
  it('returns the SAME reference when nothing changed (no re-render / measure loop)', () => {
    const prev: MemberDims = { 'member:a:0': { width: 180, height: 92 } };
    const result = mergeMemberDims(prev, { 'member:a:0': { width: 180, height: 92 } });
    expect(result).toBe(prev);
  });

  it('adds a newly measured member', () => {
    const prev: MemberDims = { 'member:a:0': { width: 180, height: 92 } };
    const result = mergeMemberDims(prev, { 'member:a:1': { width: 180, height: 60 } });
    expect(result).not.toBe(prev);
    expect(result).toEqual({
      'member:a:0': { width: 180, height: 92 },
      'member:a:1': { width: 180, height: 60 },
    });
  });

  it('updates a member whose measured size changed', () => {
    const prev: MemberDims = { 'member:a:0': { width: 180, height: 48 } };
    const result = mergeMemberDims(prev, { 'member:a:0': { width: 180, height: 110 } });
    expect(result).not.toBe(prev);
    expect(result['member:a:0']).toEqual({ width: 180, height: 110 });
  });

  it('keeps unrelated existing entries when merging', () => {
    const prev: MemberDims = {
      'member:a:0': { width: 180, height: 92 },
      'member:a:1': { width: 180, height: 60 },
    };
    const result = mergeMemberDims(prev, { 'member:a:1': { width: 180, height: 61 } });
    expect(result['member:a:0']).toBe(prev['member:a:0']);
    expect(result['member:a:1']).toEqual({ width: 180, height: 61 });
  });
});
