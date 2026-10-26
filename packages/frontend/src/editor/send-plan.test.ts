import { act, renderHook } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import {
  allDry,
  allLive,
  liveUpTo,
  readSendPlan,
  resetSendPlanCache,
  sendingSteps,
  sendSummary,
  useSendPlan,
  withSendPlan,
} from './send-plan';
import type { NodeManifest, PortSpec } from './types';

const port = (name: string, type: PortSpec['type'] = 'main'): PortSpec => ({
  name,
  type,
  required: false,
});

const manifest = (name: string, overrides: Partial<NodeManifest> = {}): NodeManifest => ({
  name,
  display_name: name,
  description: '',
  category: 'test',
  kind: 'action',
  inputs: [port('main')],
  outputs: [port('main')],
  params: [],
  ...overrides,
});

const MANIFESTS = new Map<string, NodeManifest>([
  ['t.trigger', manifest('t.trigger', { kind: 'trigger', inputs: [] })],
  ['t.action', manifest('t.action')],
  ['t.send', manifest('t.send', { side_effecting: true, supports_dry_run: true })],
  [
    't.http',
    manifest('t.http', {
      side_effecting: true,
      supports_dry_run: true,
      safe_when: { method: ['GET', 'HEAD'] },
      params: [{ name: 'method', label: 'Method', type: 'options', default: 'GET' } as never],
    }),
  ],
]);

// trigger → topic → voice → s3 → upload; `get` is an HTTP GET (safe).
const NODES = [
  { id: 'trigger', type: 't.trigger' },
  { id: 'topic', type: 't.action' },
  { id: 'voice', type: 't.http', params: { method: 'POST' } },
  { id: 's3', type: 't.send' },
  { id: 'upload', type: 't.send' },
  { id: 'get', type: 't.http', params: { method: 'GET' } },
];
const edge = (source: string, target: string) => ({ source, target, sourceHandle: 'out-main' });
const GRAPH = {
  nodeTypes: new Map(NODES.map((node) => [node.id, node.type])),
  manifests: MANIFESTS,
  edges: [edge('trigger', 'topic'), edge('topic', 'voice'), edge('voice', 's3'), edge('s3', 'upload')],
};

beforeEach(() => {
  sessionStorage.clear();
  resetSendPlanCache();
});

describe('sendingSteps', () => {
  it('lists side-effecting steps in order and leaves out a safe GET', () => {
    expect(sendingSteps(NODES, MANIFESTS)).toEqual(['voice', 's3', 'upload']);
  });
});

describe('presets', () => {
  const sending = ['voice', 's3', 'upload'];

  it('all dry is empty and all live is every sending step', () => {
    expect(allDry()).toEqual([]);
    expect(allLive(sending)).toEqual(sending);
  });

  it('live up to here is the step and what it depends on, nothing after', () => {
    expect(liveUpTo('s3', sending, GRAPH)).toEqual(['voice', 's3']);
    expect(liveUpTo('voice', sending, GRAPH)).toEqual(['voice']);
    expect(liveUpTo('topic', sending, GRAPH)).toEqual([]);
  });

  it('counts a $node() reference as a dependency', () => {
    const params = new Map<string, unknown>([['upload', { url: '{{ $node("get").json.url }}' }]]);
    const graph = { ...GRAPH, edges: [], params };
    expect(liveUpTo('upload', ['upload', 'get'], graph)).toEqual(['upload', 'get']);
  });
});

describe('withSendPlan', () => {
  it('always sends a guarded run with the live list', () => {
    expect(withSendPlan({ scope: 'from' }, ['voice'])).toEqual({
      scope: 'from',
      dryRun: true,
      live: ['voice'],
    });
    expect(withSendPlan({}, [])).toEqual({ dryRun: true, live: [] });
  });
});

describe('sendSummary', () => {
  it('names the state the closed control shows', () => {
    expect(sendSummary([], [])).toEqual({ kind: 'none', live: 0, dry: 0 });
    expect(sendSummary([], ['a', 'b'])).toEqual({ kind: 'all_dry', live: 0, dry: 2 });
    expect(sendSummary(['a'], ['a', 'b'])).toEqual({ kind: 'mixed', live: 1, dry: 1 });
    expect(sendSummary(['a', 'b'], ['a', 'b'])).toEqual({ kind: 'all_live', live: 2, dry: 0 });
  });

  it('ignores a live id that is no longer a sending step', () => {
    expect(sendSummary(['gone'], ['a'])).toEqual({ kind: 'all_dry', live: 0, dry: 1 });
  });
});

describe('useSendPlan', () => {
  it('defaults to all dry', () => {
    const { result } = renderHook(() => useSendPlan('flow-1'));
    expect(result.current.live).toEqual([]);
    expect(result.current.source).toBe('session');
  });

  it('shares one setting between every reader of a flow, and keeps flows apart', () => {
    const toolbar = renderHook(() => useSendPlan('flow-1'));
    const panel = renderHook(() => useSendPlan('flow-1'));
    const other = renderHook(() => useSendPlan('flow-2'));
    act(() => panel.result.current.setLive(['voice']));
    expect(toolbar.result.current.live).toEqual(['voice']);
    expect(readSendPlan('flow-1')).toEqual(['voice']);
    expect(other.result.current.live).toEqual([]);
  });

  it('survives a reload through sessionStorage', () => {
    const { result } = renderHook(() => useSendPlan('flow-1'));
    act(() => result.current.setLive(['s3', 'voice']));
    resetSendPlanCache();
    expect(readSendPlan('flow-1')).toEqual(['s3', 'voice']);
  });

  it('falls back to all dry when storage is unavailable', () => {
    const spy = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked');
    });
    expect(readSendPlan('flow-3')).toEqual([]);
    spy.mockRestore();
  });

  it('hands the setting to a picked case, and writes to the case, not the session', () => {
    const save = vi.fn();
    const { result } = renderHook(() => useSendPlan('flow-1', { live: ['upload'], save }));
    expect(result.current.live).toEqual(['upload']);
    expect(result.current.source).toBe('case');
    act(() => result.current.setLive(['voice', 'upload']));
    expect(save).toHaveBeenCalledWith(['upload', 'voice']);
    expect(readSendPlan('flow-1')).toEqual([]);
  });
});
