import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { StepOut } from '../lib/flows';
import { autoPickStep, proposalTarget, RunDetailPage } from './RunDetailPage';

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

/** fetch stub routed by path — one map covers run, steps, manifests, output.
 *  Returns the mock so tests can assert on recorded POST bodies. */
function stubApi(routes: Record<string, unknown>) {
  const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
    async (input) => {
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
    },
  );
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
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

describe('proposalTarget', () => {
  it('maps step types to their instruction surface', () => {
    expect(
      proposalTarget(step({ node_type: 'crew.delegate', node_id: 'delegate:3:researcher' })),
    ).toEqual({ body: { member_name: 'researcher' }, label: 'researcher’s instructions' });
    expect(proposalTarget(step({ node_type: 'crew.usage', node_id: 'crew-usage:1' }))).toEqual({
      body: {},
      label: 'the crew’s instructions',
    });
    expect(proposalTarget(step({ node_type: 'tamtree.llm_chat', node_id: 'chat' }))).toEqual({
      body: { node_id: 'chat', param: 'system_prompt' },
      label: 'this step’s system prompt',
    });
    expect(proposalTarget(step({ node_type: 'tamtree.set' }))).toBeNull();
  });
});

describe('trace-to-fix actions', () => {
  it('adds the selected step as an eval case in a chosen suite', async () => {
    const fetchMock = stubApi(
      baseRoutes({
        '/api/eval-suites': { items: [{ id: 's1', name: 'Refund answers', case_count: 2 }] },
        [`/api/eval-suites/s1/cases/from-run/${RUN_ID}`]: { id: 'c1', suite_id: 's1' },
      }),
    );
    mount();

    // The last step ("greet") is auto-selected; a data node still seeds cases.
    fireEvent.click(await screen.findByText('Add to eval suite'));
    await screen.findByText('Refund answers'); // suites loaded into the picker
    fireEvent.change(screen.getByLabelText('Which suite should test it?'), {
      target: { value: 's1' },
    });
    fireEvent.click(screen.getByText('Save as test case'));

    expect(await screen.findByText(/now a test case in/)).toBeTruthy();
    const seed = fetchMock.mock.calls.find(([url]) =>
      String(url).includes(`/api/eval-suites/s1/cases/from-run/${RUN_ID}`),
    );
    expect(seed).toBeTruthy();
    expect(seed?.[1]?.method).toBe('POST');
    expect(JSON.parse(String(seed?.[1]?.body))).toEqual({ node_id: 'greet' });
  });

  it('suggests a member instruction fix from a crew delegation step', async () => {
    const fetchMock = stubApi(
      baseRoutes({
        [`/api/runs/${RUN_ID}/steps`]: {
          items: [
            step({
              node_type: 'crew.delegate',
              node_id: 'delegate:3:researcher',
              duration_ms: 900,
            }),
          ],
        },
        [`/api/runs/${RUN_ID}/nodes/delegate:3:researcher/output`]: {
          node_id: 'delegate:3:researcher',
          output_ref: null,
          ports: {},
        },
        '/api/change-proposals': { id: 'p1', status: 'open' },
      }),
    );
    mount();

    fireEvent.click(await screen.findByText('Suggest a fix'));
    fireEvent.change(
      await screen.findByLabelText(/What should researcher’s instructions say instead\?/),
      { target: { value: 'Always cite the source.' } },
    );
    fireEvent.click(screen.getByText('Save suggestion'));

    expect(await screen.findByText(/Suggestion saved/)).toBeTruthy();
    const created = fetchMock.mock.calls.find(
      ([url, init]) => String(url).includes('/api/change-proposals') && init?.method === 'POST',
    );
    expect(created).toBeTruthy();
    expect(JSON.parse(String(created?.[1]?.body))).toEqual({
      run_id: RUN_ID,
      proposed_value: 'Always cite the source.',
      rationale: '',
      member_name: 'researcher',
    });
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
