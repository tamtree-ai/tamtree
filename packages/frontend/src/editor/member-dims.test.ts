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

  it('drops non-dimension synthetic changes entirely (they belong to no state)', () => {
    const changes: Change[] = [
      { id: 'member:agent_1:0', type: 'select', selected: true },
      { id: 'member:agent_1:1', type: 'position', position: { x: 1, y: 2 } },
      { id: 'member:agent_1:0', type: 'remove' },
    ];
    const { realChanges, memberDims } = partitionMemberChanges(changes);
    expect(realChanges).toEqual([]);
    expect(memberDims).toEqual({});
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
