/**
 * The four panels that used to share `/evals`'s 0.68fr column, now that a suite
 * is a record with a page: its checks, its runs, the workflows it gates, and
 * which model grades it.
 *
 * The behavioural tests here — run the suite, open a run, write a check —
 * came from `EvalsPage.test.tsx` and assert the same outcomes against the same
 * stubs. What is new is the confirms: deleting a check and removing a gate both
 * used to fire on a single click of a text button.
 */

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ToastProvider } from '../components/ui';
import { EvalSuiteDetailPage } from './EvalSuiteDetailPage';

const SUITE = {
  id: 's1',
  name: 'Refund answers',
  description: 'customer refunds',
  judge_profile_name: null,
  case_count: 2,
  kind: 'standard',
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

function stubApi({ suites = [SUITE], cases = CASES, runs = RUNS } = {}) {
  const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
    async (input, init) => {
      const path = String(input).replace(/^https?:\/\/[^/]+/, '').split('?')[0];
      const method = init?.method ?? 'GET';
      const json = (body: unknown, status = 200) =>
        new Response(JSON.stringify(body), {
          status,
          headers: { 'Content-Type': 'application/json' },
        });
      if (method === 'DELETE') return new Response(null, { status: 204 });
      if (method === 'POST' && path === '/api/eval-suites/s1/run') {
        return json({ ...RUNS.items[0], id: 'er2', status: 'queued', score: null }, 202);
      }
      if (method === 'POST' && path === '/api/eval-suites/s1/cases') {
        return json(CASES.items[0], 201);
      }
      if (path === '/api/eval-suites') return json({ items: suites });
      if (path === '/api/eval-suites/s1/cases') return json(cases);
      if (path === '/api/eval-suites/s1/runs/er1') return json(RUN_DETAIL);
      if (path === '/api/eval-suites/s1/runs') return json(runs);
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
      <ToastProvider>
        <MemoryRouter initialEntries={['/evals/s1']}>
          <Routes>
            <Route path="/evals" element={<p>Evaluations listing</p>} />
            <Route path="/evals/:id" element={<EvalSuiteDetailPage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('EvalSuiteDetailPage', () => {
  /* The mirror of the listing's header test. A detail page calls
     `usePageHeader`, so the shell bar carries the breadcrumb *and* the page
     carries its own hero — one `<h1>`, in the hero. */
  it('renders one <h1>, and it is the suite name', async () => {
    stubApi();
    mount();
    const headings = await screen.findAllByRole('heading', { level: 1 });
    expect(headings).toHaveLength(1);
    expect(headings[0].textContent).toContain('Refund answers');
  });

  it('lists the suite’s checks with their source and rules', async () => {
    stubApi();
    mount();
    expect(await screen.findByText('Damaged item → refund offer')).toBeTruthy();
    expect(screen.getByText(/from a real run/)).toBeTruthy();
    expect(screen.getByText(/from a thumbs-down/)).toBeTruthy();
    expect(screen.getByText(/must say “full refund”/)).toBeTruthy();
  });

  it('shows which workflows this suite gates, and at what mark', async () => {
    stubApi();
    mount();
    expect(await screen.findByText('Needs ≥ 90%')).toBeTruthy();
  });

  it('runs the suite against a published workflow', async () => {
    const fetchMock = stubApi();
    mount();
    await screen.findByText('Damaged item → refund offer');

    fireEvent.click(screen.getByRole('combobox', { name: 'Workflow to test' }));
    fireEvent.click(await screen.findByRole('option', { name: 'Support Assistant' }));
    fireEvent.click(screen.getByRole('button', { name: 'Run suite' }));

    const started = await waitFor(() => {
      const hit = fetchMock.mock.calls.find(
        ([url, init]) => String(url).includes('/api/eval-suites/s1/run') && init?.method === 'POST',
      );
      if (!hit) throw new Error('not started yet');
      return hit;
    });
    expect(JSON.parse(String(started[1]?.body))).toEqual({ flow_id: 'flow-1' });
  });

  it('runs a shared suite on Live by default, or on the draft when picked (B7)', async () => {
    const fetchMock = stubApi({
      runs: { items: [{ ...RUNS.items[0], id: 'er0', flow_version: 0 }] },
    });
    mount();
    // A draft eval run says Draft, not "v0".
    expect(await screen.findByText('Support Assistant · Draft')).toBeTruthy();

    fireEvent.click(screen.getByRole('combobox', { name: 'Workflow to test' }));
    fireEvent.click(await screen.findByRole('option', { name: 'Support Assistant' }));
    const target = await screen.findByRole('combobox', { name: 'Run against' });
    expect(target).toHaveTextContent('Live v3');
    fireEvent.keyDown(target, { key: 'ArrowDown' });
    fireEvent.click(await screen.findByRole('option', { name: 'Draft' }));
    fireEvent.click(screen.getByRole('button', { name: 'Run suite' }));

    const started = await waitFor(() => {
      const hit = fetchMock.mock.calls.find(
        ([url, init]) => String(url).includes('/api/eval-suites/s1/run') && init?.method === 'POST',
      );
      if (!hit) throw new Error('not started yet');
      return hit;
    });
    expect(JSON.parse(String(started[1]?.body))).toEqual({ flow_id: 'flow-1', draft: true });
  });

  it('opens a run to show per-case pass/fail', async () => {
    stubApi();
    mount();

    fireEvent.click(await screen.findByText('Support Assistant · v3'));
    expect(await screen.findByText('Fail')).toBeTruthy();
    expect(screen.getByText('judge scored 2.0 below threshold 3.5')).toBeTruthy();
    expect(screen.getByText('Pass')).toBeTruthy();
  });

  it('creates a check from plain-language rules', async () => {
    const fetchMock = stubApi();
    mount();

    fireEvent.click(await screen.findByRole('button', { name: 'Write another check' }));
    fireEvent.change(screen.getByLabelText('What does the customer say?'), {
      target: { value: 'Will I pay customs fees?' },
    });
    fireEvent.change(screen.getByLabelText('Rule 1 text'), {
      target: { value: 'duties are included at checkout' },
    });
    fireEvent.click(screen.getByRole('combobox', { name: 'Rule 1 kind' }));
    fireEvent.click(await screen.findByRole('option', { name: 'must say' }));
    fireEvent.click(screen.getByRole('button', { name: 'Create check' }));

    const created = await waitFor(() => {
      const hit = fetchMock.mock.calls.find(
        ([url, init]) =>
          String(url).includes('/api/eval-suites/s1/cases') && init?.method === 'POST',
      );
      if (!hit) throw new Error('not created yet');
      return hit;
    });
    expect(JSON.parse(String(created[1]?.body))).toEqual({
      name: '',
      input: { message: 'Will I pay customs fees?' },
      assertions: [{ type: 'contains', value: 'duties are included at checkout' }],
    });
  });

  /* All three destructive actions on this page fired on a single click of a
     text button before it was a detail page. */
  it('deletes a check only after confirming', async () => {
    const fetchMock = stubApi();
    mount();

    fireEvent.click(
      await screen.findByRole('button', { name: 'Delete Damaged item → refund offer' }),
    );
    fireEvent.click(await screen.findByRole('button', { name: 'Cancel' }));

    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'DELETE')).toBe(false),
    );
  });

  it('removes a gate only after confirming', async () => {
    const fetchMock = stubApi();
    mount();

    fireEvent.click(
      await screen.findByRole('button', { name: 'Remove the gate on Support Assistant' }),
    );
    fireEvent.click(await screen.findByRole('button', { name: 'Remove gate' }));

    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(
          ([url, init]) => init?.method === 'DELETE' && String(url).includes('/gates/'),
        ),
      ).toBe(true),
    );
  });

  it('keeps Delete suite in the overflow, behind a confirm, and returns to the listing', async () => {
    const fetchMock = stubApi();
    mount();
    await screen.findByText('Damaged item → refund offer');

    fireEvent.pointerDown(
      screen.getByRole('button', { name: 'More actions for Refund answers' }),
      { button: 0, pointerType: 'mouse' },
    );
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Delete suite' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Delete' }));

    expect(await screen.findByText('Evaluations listing')).toBeTruthy();
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'DELETE')).toBe(true);
  });

  /* The rail reports what the last run found. A suite that has never run has
     no score, and `0%` would read as a measurement of a perfectly bad answer. */
  it('reports the last run in the rail, and says so plainly when there is none', async () => {
    stubApi();
    const first = mount();
    // Scoped to the rail's own stat row: the score also appears on the run it
    // came from, which is the point — the rail repeats it where you land.
    const score = await screen.findByText('Score');
    expect(within(score.parentElement!).getByText('50%')).toBeTruthy();
    first.unmount();

    stubApi({ runs: { items: [] } });
    mount();
    expect(await screen.findByText(/hasn’t run yet/)).toBeTruthy();
    expect(screen.queryByText('0%')).toBeNull();
  });

  it('says an empty suite has nothing to test', async () => {
    stubApi({ suites: [{ ...SUITE, case_count: 0 }], cases: { items: [] }, runs: { items: [] } });
    mount();
    expect(await screen.findByText('No checks yet.')).toBeTruthy();
    expect(screen.getByText(/Write a check first/)).toBeTruthy();
  });

  it('says so when the suite does not exist', async () => {
    stubApi({ suites: [] });
    mount();
    expect(await screen.findByText(/doesn’t exist, or it was removed/)).toBeTruthy();
  });
});
