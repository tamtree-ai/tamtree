import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { assertionClause, EvalsPage } from './EvalsPage';

const SUITE = {
  id: 's1',
  name: 'Refund answers',
  description: 'customer refunds',
  judge_profile_name: null,
  case_count: 2,
};

const CASES = {
  items: [
    {
      id: 'c1',
      suite_id: 's1',
      name: 'Damaged item → refund offer',
      input: { message: 'my mug arrived broken' },
      assertions: [{ type: 'contains', value: 'full refund' }],
      weight: 1,
      source: 'run',
      source_run_id: 'run-1',
    },
    {
      id: 'c2',
      suite_id: 's1',
      name: 'Angry customer',
      input: {},
      assertions: [{ type: 'judge', rubric: 'Stays calm and helpful', threshold: 3.5 }],
      weight: 1,
      source: 'feedback',
      source_run_id: null,
    },
  ],
};

const FLOWS = {
  items: [
    {
      id: 'flow-1',
      name: 'Support Assistant',
      flow_type: 'crew',
      definition: null,
      published_version: 3,
      is_active: true,
      publish_status: 'idle',
      created_at: '2026-07-01T00:00:00',
      updated_at: '2026-07-01T00:00:00',
    },
  ],
};

const RUNS = {
  items: [
    {
      id: 'er1',
      suite_id: 's1',
      flow_id: 'flow-1',
      flow_version: 3,
      status: 'succeeded',
      score: 0.5,
      error: null,
      created_at: '2026-07-11T09:00:00',
      completed_at: '2026-07-11T09:02:00',
    },
  ],
};

const RUN_DETAIL = {
  ...RUNS.items[0],
  results: [
    { case_id: 'c1', run_id: 'r1', name: 'Damaged item → refund offer', passed: true, weight: 1, detail: null, results: [] },
    { case_id: 'c2', run_id: 'r2', name: 'Angry customer', passed: false, weight: 1, detail: 'judge scored 2.0 below threshold 3.5', results: [] },
  ],
};

function stubApi() {
  const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
    async (input, init) => {
      const path = String(input).replace(/^https?:\/\/[^/]+/, '').split('?')[0];
      const method = init?.method ?? 'GET';
      const json = (body: unknown, status = 200) =>
        new Response(JSON.stringify(body), {
          status,
          headers: { 'Content-Type': 'application/json' },
        });
      if (method === 'POST' && path === '/api/eval-suites/s1/run') {
        return json({ ...RUNS.items[0], id: 'er2', status: 'queued', score: null }, 202);
      }
      if (method === 'POST' && path === '/api/eval-suites/s1/cases') {
        return json(CASES.items[0], 201);
      }
      if (path === '/api/eval-suites') return json({ items: [SUITE] });
      if (path === '/api/eval-suites/s1/cases') return json(CASES);
      if (path === '/api/eval-suites/s1/runs/er1') return json(RUN_DETAIL);
      if (path === '/api/eval-suites/s1/runs') return json(RUNS);
      if (path === '/api/flows') return json(FLOWS);
      if (path === '/api/flows/flow-1/gates') {
        return json({ items: [{ suite_id: 's1', suite_name: 'Refund answers', threshold: 0.9 }] });
      }
      if (path === '/api/models') return json({ items: [] });
      return json({ error: { code: 'not_found', message: `no stub for ${path}` } }, 404);
    },
  );
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <EvalsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('assertionClause', () => {
  it('renders assertions in plain language', () => {
    expect(assertionClause({ type: 'contains', value: 'refund' })).toBe('must say “refund”');
    expect(assertionClause({ type: 'not_contains', value: 'fees' })).toBe('must not say “fees”');
    expect(assertionClause({ type: 'judge', rubric: 'Stays calm\nmore' })).toBe(
      'judged: Stays calm',
    );
    expect(assertionClause({ type: 'cost_under' })).toBe('cost under');
  });
});

describe('EvalsPage', () => {
  /* The header flip, at runtime. The source rule in `page-conformance.test.ts`
     says this page renders its own `PageHeader` and never calls `usePageHeader`;
     this says what that buys — the shell bar is left showing a breadcrumb, so
     there is exactly one `<h1>` on screen rather than two saying the same thing. */
  it('renders exactly one <h1> — the shell bar keeps its breadcrumb', async () => {
    stubApi();
    mount();
    await screen.findByRole('heading', { level: 1 });
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
  });


  it('lists suites with their checks, sources, and gates', async () => {
    stubApi();
    mount();

    expect(await screen.findByText('Refund answers')).toBeTruthy();
    expect(await screen.findByText('Damaged item → refund offer')).toBeTruthy();
    expect(screen.getByText(/from a real run/)).toBeTruthy();
    expect(screen.getByText(/from feedback 👎/)).toBeTruthy();
    expect(screen.getByText(/must say “full refund”/)).toBeTruthy();
    // The gate panel found flow-1 gating this suite at 90%.
    expect(await screen.findByText('needs ≥ 90%')).toBeTruthy();
  });

  it('runs the suite against a published workflow', async () => {
    const fetchMock = stubApi();
    mount();

    await screen.findAllByRole('option', { name: 'Support Assistant' }); // flows loaded
    fireEvent.change(screen.getByLabelText('Workflow to test'), {
      target: { value: 'flow-1' },
    });
    fireEvent.click(screen.getByText('▶ Run suite'));

    await screen.findByText('Refund answers'); // page settles
    const started = fetchMock.mock.calls.find(
      ([url, init]) => String(url).includes('/api/eval-suites/s1/run') && init?.method === 'POST',
    );
    expect(started).toBeTruthy();
    expect(JSON.parse(String(started?.[1]?.body))).toEqual({ flow_id: 'flow-1' });
  });

  it('opens a run to show per-case pass/fail', async () => {
    stubApi();
    mount();

    fireEvent.click(await screen.findByText('Support Assistant · v3'));
    expect(await screen.findByText('✕ Fail')).toBeTruthy();
    expect(screen.getByText('judge scored 2.0 below threshold 3.5')).toBeTruthy();
    expect(screen.getByText('✓ Pass')).toBeTruthy();
  });

  it('creates a check from plain-language rules', async () => {
    const fetchMock = stubApi();
    mount();

    fireEvent.click(await screen.findByText('+ New check'));
    fireEvent.change(screen.getByLabelText('What does the customer say?'), {
      target: { value: 'Will I pay customs fees?' },
    });
    fireEvent.change(screen.getByLabelText('Rule 1 text'), {
      target: { value: 'duties are included at checkout' },
    });
    fireEvent.change(screen.getByLabelText('Rule 1 kind'), { target: { value: 'contains' } });
    fireEvent.click(screen.getByText('Create check'));

    await screen.findByText('Refund answers'); // dialog closes, page settles
    const created = fetchMock.mock.calls.find(
      ([url, init]) => String(url).includes('/api/eval-suites/s1/cases') && init?.method === 'POST',
    );
    expect(created).toBeTruthy();
    expect(JSON.parse(String(created?.[1]?.body))).toEqual({
      name: '',
      input: { message: 'Will I pay customs fees?' },
      assertions: [{ type: 'contains', value: 'duties are included at checkout' }],
    });
  });
});
