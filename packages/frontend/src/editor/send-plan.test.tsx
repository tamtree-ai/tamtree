import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const getRunPlan = vi.fn();
vi.mock('../lib/flows', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../lib/flows')>()),
  getRunPlan: (...args: unknown[]) => getRunPlan(...args),
}));

import {
  allDry,
  allLive,
  liveUpTo,
  planSentence,
  presetName,
  previewOf,
  readSendPlan,
  resetSendPlanCache,
  sendingSteps,
  sendSummary,
  usePlanFor,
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

  it('shares one setting between every reader of a flow, and keeps flows apart', async () => {
    const toolbar = renderHook(() => useSendPlan('flow-1'));
    const panel = renderHook(() => useSendPlan('flow-1'));
    const other = renderHook(() => useSendPlan('flow-2'));
    await act(async () => {
      await panel.result.current.setLive(['voice']);
    });
    expect(toolbar.result.current.live).toEqual(['voice']);
    expect(readSendPlan('flow-1')).toEqual(['voice']);
    expect(other.result.current.live).toEqual([]);
  });

  it('survives a reload through sessionStorage', async () => {
    const { result } = renderHook(() => useSendPlan('flow-1'));
    await act(async () => {
      await result.current.setLive(['s3', 'voice']);
    });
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

  it('hands the setting to a picked case, and writes to the case, not the session', async () => {
    const save = vi.fn();
    const { result } = renderHook(() => useSendPlan('flow-1', { live: ['upload'], save }));
    expect(result.current.live).toEqual(['upload']);
    expect(result.current.source).toBe('case');
    await act(async () => {
      await result.current.setLive(['voice', 'upload']);
    });
    expect(save).toHaveBeenCalledWith(['upload', 'voice']);
    expect(readSendPlan('flow-1')).toEqual([]);
  });
});

describe('usePlanFor', () => {
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      {children}
    </QueryClientProvider>
  );

  beforeEach(() => {
    getRunPlan.mockReset();
    getRunPlan.mockResolvedValue({ plan: [] });
  });

  it('asks for nothing until the button is hovered, focused or its control opened', () => {
    renderHook(() => usePlanFor({ flowId: 'f1', scope: 'flow', live: [] }, false), { wrapper });
    expect(getRunPlan).not.toHaveBeenCalled();
  });

  it('plans the run the button will start: guarded, with the live list', async () => {
    const request = { flowId: 'f1', scope: 'from' as const, startNodeId: 'voice', live: ['voice'] };
    const { result } = renderHook(() => usePlanFor(request, true), { wrapper });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(getRunPlan).toHaveBeenCalledWith('f1', 'voice', {
      scope: 'from',
      dryRun: true,
      live: ['voice'],
    });
  });

  it('leaves the live list to a picked case (D2)', async () => {
    const request = { flowId: 'f1', scope: 'flow' as const, caseId: 'c1', live: ['voice'] };
    const { result } = renderHook(() => usePlanFor(request, true), { wrapper });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(getRunPlan).toHaveBeenCalledWith('f1', undefined, { caseId: 'c1', dryRun: true, live: [] });
  });
});

const plan = (overrides: Array<Partial<import('../lib/flows').PlanStep>>) =>
  overrides.map((step, index) => ({
    node_id: `s${index}`,
    node_type: 't',
    name: 'step',
    how: 'run' as const,
    from_run_id: null,
    side_effecting: false,
    mode: null,
    ...step,
  }));

describe('previewOf', () => {
  it('scopes to what runs or stands in, and forecasts each send', () => {
    const preview = previewOf(
      plan([
        { node_id: 'topic', how: 'pinned' },
        { node_id: 'voice', side_effecting: true, mode: 'dry_run' },
        { node_id: 's3', side_effecting: true, mode: 'live', fed_by_dry_run: ['voice'] },
        { node_id: 'yt', side_effecting: true, mode: 'blocked' },
        { node_id: 'rejected', how: 'skipped' },
      ]),
    );
    expect([...preview.scope]).toEqual(['topic', 'voice', 's3', 'yt']);
    expect(Object.fromEntries(preview.forecast)).toEqual({ voice: 'dry', s3: 'send', yt: 'blocked' });
    expect(preview.placeholderFrom.get('s3')).toEqual(['voice']);
  });
});

describe('planSentence', () => {
  it('says in one line how many steps run and what each send does', () => {
    expect(
      planSentence(
        plan([
          { node_id: 'topic' },
          { node_id: 'voice', side_effecting: true, mode: 'live' },
          { node_id: 's3', side_effecting: true, mode: 'live' },
          { node_id: 'upload', side_effecting: true, mode: 'dry_run' },
          { node_id: 'yt', side_effecting: true, mode: 'blocked' },
          { node_id: 'gone', how: 'skipped' },
        ]),
      ),
    ).toBe(
      "Runs 5 steps · voice and s3 send for real · upload stays dry · yt can't dry-run, so the run stops there",
    );
    expect(planSentence(plan([{ node_id: 'a' }]))).toBe('Runs 1 step · nothing sends');
  });
});

describe('presetName', () => {
  it('names the preset the list still matches', () => {
    expect(presetName([], ['a', 'b'])).toBe('All dry');
    expect(presetName(['b', 'a'], ['a', 'b'])).toBe('All live');
    expect(presetName(['a'], ['a', 'b'], ['a'])).toBe('Live up to here');
    expect(presetName(['b'], ['a', 'b'], ['a'])).toBeNull();
  });
});
