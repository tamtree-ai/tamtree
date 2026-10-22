/**
 * /evals/:id for a flow's own suite (flow-test-management T3/T4): the cases
 * the step workbench saved, shown as payload · pins · checks, and managed here.
 */

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ToastProvider } from '../components/ui';
import { EvalSuiteDetailPage } from './EvalSuiteDetailPage';
import { payloadLine } from './FlowCasesSection';

const SUITE = {
  id: 's1',
  name: 'Tests · Invoice reminders',
  description: '',
  judge_profile_name: null,
  case_count: 2,
  kind: 'flow_tests',
  flow_id: 'flow-1',
};

const CASES = [
  {
    id: 'c1',
    suite_id: 's1',
    name: 'seed attempt',
    input: {},
    assertions: [{ type: 'step_status', step: 'seed', status: 'succeeded' }],
    weight: 1,
    source: 'attempt',
    source_run_id: null,
    fixture: {
      v: 1,
      scope: { kind: 'step', node: 'seed' },
      trigger: { items: [{ json: { email: 'ada@example.com' } }] },
      mocks: { draft_reminder: { port: 'main', items: [{ json: { text: 'Hi' } }] } },
    },
    stale: [],
    last: { eval_run_id: 'er1', passed: true, detail: null, first_failure: null },
  },
  {
    id: 'c2',
    suite_id: 's1',
    name: 'Customer has no email',
    input: {},
    assertions: [],
    weight: 1,
    source: 'manual',
    source_run_id: null,
    fixture: { v: 1, scope: { kind: 'flow' }, trigger: { items: [{ json: {} }] } },
    stale: ['old_step'],
    last: null,
  },
];

const FLOWS = {
  items: [
    {
      id: 'flow-1',
      name: 'Invoice reminders',
      flow_type: 'pipeline',
      definition: null,
      published_version: 0,
      is_active: false,
      publish_status: 'idle',
      created_at: '2026-10-01T00:00:00',
      updated_at: '2026-10-01T00:00:00',
    },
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
      if (method === 'DELETE') return new Response(null, { status: 204 });
      if (method === 'PATCH') return json(CASES[0]);
      if (method === 'POST' && path === '/api/flows/flow-1/test-cases') return json(CASES[1], 201);
      if (method === 'POST' && path === '/api/eval-suites/s1/run') {
        return json({ id: 'er2', suite_id: 's1', flow_id: 'flow-1', flow_version: 0, status: 'queued', score: null, error: null, created_at: '2026-10-23T09:00:00', completed_at: null }, 202);
      }
      if (path === '/api/eval-suites') return json({ items: [SUITE] });
      if (path === '/api/flows/flow-1/eval-suites') {
        return json({ own: { suite: SUITE, cases: CASES, run_only: false, threshold: null }, gates: [] });
      }
      if (path === '/api/eval-suites/s1/runs') return json({ items: [] });
      if (path === '/api/flows') return json(FLOWS);
      if (path === '/api/flows/flow-1/gates') return json({ items: [] });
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
            <Route path="/flows/:id/edit" element={<p>editor</p>} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

const callsTo = (fetchMock: ReturnType<typeof stubApi>, method: string, path: string) =>
  fetchMock.mock.calls.filter(
    ([input, init]) => (init?.method ?? 'GET') === method && String(input).includes(path),
  );

afterEach(() => vi.unstubAllGlobals());

describe('payloadLine', () => {
  it('shows the first item and how many more', () => {
    expect(payloadLine({ v: 1, scope: { kind: 'flow' }, trigger: { items: [{ json: { a: 1 } }, { json: {} }] } })).toBe(
      '{"a":1} + 1 more',
    );
    expect(payloadLine(null)).toBe('No trigger payload');
  });
});

describe('EvalSuiteDetailPage for a flow suite', () => {
  it('is titled after its workflow and links back to it', async () => {
    stubApi();
    mount();
    const heading = await screen.findByRole('heading', { level: 1, name: /Tests for Invoice reminders/ });
    expect(heading).toBeTruthy();
    expect(screen.getByRole('link', { name: /Open workflow/ })).toHaveAttribute('href', '/flows/flow-1/edit');
    expect(screen.queryByText(/Test conversations/)).not.toBeInTheDocument();
    expect(screen.getByText('2 test cases')).toBeTruthy();
  });

  it('shows each case as payload, pins, checks and last result', async () => {
    stubApi();
    mount();
    const rows = await screen.findAllByTestId('flow-case-row');
    expect(rows).toHaveLength(2);
    const first = within(rows[0]);
    expect(first.getByText('{"email":"ada@example.com"}')).toBeTruthy();
    expect(first.getByText('draft_reminder')).toBeTruthy();
    expect(first.getByText('Passed')).toBeTruthy();
    expect(first.getByText(/saved from a test of one step · tests seed/)).toBeTruthy();
    const second = within(rows[1]);
    expect(second.getByText('Not run')).toBeTruthy();
    expect(second.getByText('Stale')).toBeTruthy();
    expect(second.getByText('No checks')).toBeTruthy();
    expect(first.getByRole('link', { name: 'Open seed attempt in the editor' })).toHaveAttribute(
      'href',
      '/flows/flow-1/edit?case=c1',
    );
  });

  it('renames a case', async () => {
    const fetchMock = stubApi();
    mount();
    const rows = await screen.findAllByTestId('flow-case-row');
    fireEvent.click(within(rows[0]).getByRole('button', { name: 'Rename' }));
    const dialog = await screen.findByRole('dialog');
    fireEvent.change(within(dialog).getByLabelText('Name'), { target: { value: 'Overdue invoice' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(callsTo(fetchMock, 'PATCH', '/api/eval-suites/s1/cases/c1')).toHaveLength(1));
    const [, init] = callsTo(fetchMock, 'PATCH', '/api/eval-suites/s1/cases/c1')[0];
    expect(JSON.parse(String(init?.body))).toEqual({ name: 'Overdue invoice' });
  });

  it('edits the trigger payload and keeps the rest of the fixture', async () => {
    const fetchMock = stubApi();
    mount();
    const rows = await screen.findAllByTestId('flow-case-row');
    fireEvent.click(within(rows[0]).getByRole('button', { name: 'Edit payload' }));
    const dialog = await screen.findByRole('dialog');
    const textarea = within(dialog).getByLabelText('Payload (JSON)');
    expect(textarea).toHaveValue('{\n  "email": "ada@example.com"\n}');
    fireEvent.change(textarea, { target: { value: 'not json' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Save' }));
    expect(await within(dialog).findByText('That is not valid JSON.')).toBeTruthy();
    fireEvent.change(textarea, { target: { value: '{"email": null}' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(callsTo(fetchMock, 'PATCH', '/api/eval-suites/s1/cases/c1')).toHaveLength(1));
    const [, init] = callsTo(fetchMock, 'PATCH', '/api/eval-suites/s1/cases/c1')[0];
    expect(JSON.parse(String(init?.body)).fixture).toEqual({
      ...CASES[0].fixture,
      trigger: { items: [{ json: { email: null } }] },
    });
  });

  it('deletes a case after a confirm', async () => {
    const fetchMock = stubApi();
    mount();
    const rows = await screen.findAllByTestId('flow-case-row');
    fireEvent.click(within(rows[1]).getByRole('button', { name: 'Delete Customer has no email' }));
    expect(callsTo(fetchMock, 'DELETE', '/cases/c2')).toHaveLength(0);
    fireEvent.click(await screen.findByRole('button', { name: 'Delete' }));
    await waitFor(() => expect(callsTo(fetchMock, 'DELETE', '/api/eval-suites/s1/cases/c2')).toHaveLength(1));
  });

  it('writes a new case as a trigger payload, not a conversation', async () => {
    const fetchMock = stubApi();
    mount();
    await screen.findAllByTestId('flow-case-row');
    fireEvent.click(screen.getByRole('button', { name: /New test case/ }));
    const dialog = await screen.findByRole('dialog');
    fireEvent.change(within(dialog).getByLabelText('Name'), { target: { value: 'Big invoice' } });
    fireEvent.change(within(dialog).getByLabelText('Payload (JSON)'), { target: { value: '{"amount": 5000}' } });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(callsTo(fetchMock, 'POST', '/api/flows/flow-1/test-cases')).toHaveLength(1));
    const [, init] = callsTo(fetchMock, 'POST', '/api/flows/flow-1/test-cases')[0];
    expect(JSON.parse(String(init?.body))).toEqual({
      name: 'Big invoice',
      source: 'manual',
      fixture: { v: 1, scope: { kind: 'flow' }, trigger: { items: [{ json: { amount: 5000 } }] } },
    });
  });

  it('runs all tests against the draft, with no workflow picker', async () => {
    const fetchMock = stubApi();
    mount();
    await screen.findAllByTestId('flow-case-row');
    expect(screen.queryByLabelText('Workflow to test')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Run all tests/ }));
    await waitFor(() => expect(callsTo(fetchMock, 'POST', '/api/eval-suites/s1/run')).toHaveLength(1));
    const [, init] = callsTo(fetchMock, 'POST', '/api/eval-suites/s1/run')[0];
    expect(JSON.parse(String(init?.body))).toEqual({ flow_id: 'flow-1', draft: true });
  });
});
