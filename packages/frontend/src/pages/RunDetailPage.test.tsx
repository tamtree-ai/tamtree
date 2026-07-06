import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { StepOut } from '../lib/flows';
import { autoPickStep, RunDetailPage } from './RunDetailPage';

const RUN_ID = '01980000-0000-7000-8000-00000000000a';

const step = (overrides: Partial<StepOut>): StepOut => ({
  step_index: 0,
  node_id: 'start',
  node_type: 'tamtree.manual_trigger',
  status: 'succeeded',
  output_ref: null,
  duration_ms: 12,
  error: null,
  ...overrides,
});

const MANIFESTS = {
  items: [
    {
      name: 'tamtree.manual_trigger',
      display_name: 'Manual trigger',
      description: '',
      category: 'Triggers',
      kind: 'trigger',
      inputs: [],
      outputs: [],
      params: [],
    },
    {
      name: 'tamtree.set',
      display_name: 'Set Fields',
      description: '',
      category: 'Data',
      kind: 'action',
      inputs: [],
      outputs: [],
      params: [],
    },
  ],
};

/** fetch stub routed by path — one map covers run, steps, manifests, output. */
function stubApi(routes: Record<string, unknown>) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      const path = String(input).replace(/^https?:\/\/[^/]+/, '').split('?')[0];
      const hit = routes[path];
      if (hit === undefined) {
        return new Response(
          JSON.stringify({ error: { code: 'not_found', message: `no stub for ${path}` } }),
          { status: 404, headers: { 'Content-Type': 'application/json' } },
        );
      }
      return new Response(JSON.stringify(hit), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      });
    }),
  );
}

function baseRoutes(overrides: Record<string, unknown> = {}) {
  return {
    '/api/node-types': MANIFESTS,
    [`/api/runs/${RUN_ID}`]: {
      id: RUN_ID,
      flow_id: 'flow-1',
      flow_version: 0,
      status: 'succeeded',
      error: null,
      created_at: '2026-07-06T10:00:00',
      started_at: '2026-07-06T10:00:01',
      completed_at: '2026-07-06T10:00:03',
      flow_name: 'Support Assistant',
      trigger_type: 'api',
      step_count: 2,
    },
    [`/api/runs/${RUN_ID}/steps`]: {
      items: [
        step({}),
        step({ step_index: 1, node_id: 'greet', node_type: 'tamtree.set', duration_ms: 34 }),
      ],
    },
    [`/api/runs/${RUN_ID}/nodes/greet/output`]: {
      node_id: 'greet',
      output_ref: 'ref',
      ports: { main: [{ json: { greeting: 'hello' } }] },
    },
    ...overrides,
  };
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/runs/${RUN_ID}`]}>
        <Routes>
          <Route path="/runs/:id" element={<RunDetailPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('autoPickStep', () => {
  it('opens the failure when there is one, else the last step', () => {
    const ok = step({});
    const failed = step({ step_index: 1, node_id: 'x', status: 'failed' });
    const last = step({ step_index: 2, node_id: 'y' });
    expect(autoPickStep([ok, failed, last])).toBe(failed);
    expect(autoPickStep([ok, last])).toBe(last);
    expect(autoPickStep([])).toBeNull();
  });
});

describe('RunDetailPage', () => {
  it('renders the timeline with manifest names and per-step durations', async () => {
    stubApi(baseRoutes());
    mount();

    expect(await screen.findByText('Support Assistant')).toBeTruthy();
    expect(await screen.findByText('1 · Manual trigger')).toBeTruthy();
    expect(screen.getByText('2 · Set Fields')).toBeTruthy();
    expect(screen.getAllByText('0.0 s').length).toBeGreaterThanOrEqual(2); // 12 ms + 34 ms rows
    // The last step is auto-selected and its persisted output is shown.
    expect(await screen.findByText('Step 2 · Set Fields')).toBeTruthy();
    expect(await screen.findByText(/"greeting": "hello"/)).toBeTruthy();
  });

  it('auto-selects the failed step and shows its error', async () => {
    stubApi(
      baseRoutes({
        [`/api/runs/${RUN_ID}/steps`]: {
          items: [
            step({}),
            step({
              step_index: 1,
              node_id: 'greet',
              node_type: 'tamtree.set',
              status: 'failed',
              error: { message: 'boom: bad expression' },
            }),
          ],
        },
        [`/api/runs/${RUN_ID}/nodes/greet/output`]: {
          node_id: 'greet',
          output_ref: null,
          ports: {},
        },
      }),
    );
    mount();

    expect(await screen.findByText('Step 2 · Set Fields')).toBeTruthy();
    expect(await screen.findByText('boom: bad expression')).toBeTruthy();
  });
});
