import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { FeedbackPage } from './FeedbackPage';

const FEEDBACK = {
  items: [
    {
      id: 'f1',
      run_id: 'run-1',
      flow_id: 'flow-1',
      rating: 1,
      comment: 'It told me returns take 30 days — the box says 14',
      seeded_case_id: 'case-1',
      created_at: '2026-07-11T10:00:00',
    },
    {
      id: 'f2',
      run_id: 'run-2',
      flow_id: 'flow-1',
      rating: 5,
      comment: 'Sorted my duplicate charge in two minutes, brilliant',
      seeded_case_id: null,
      created_at: '2026-07-11T09:00:00',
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

function stubApi() {
  const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
    async (input, init) => {
      const path = String(input).replace(/^https?:\/\/[^/]+/, '').split('?')[0];
      const json = (body: unknown) =>
        new Response(JSON.stringify(body), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      if (init?.method === 'PUT' && path === '/api/eval-suites/online-config') {
        return json({ sample_pct: 10, drift_delta: 0.15 });
      }
      if (path === '/api/eval-suites/online-config') return json({ sample_pct: 0, drift_delta: 0.1 });
      if (path === '/api/feedback') return json(FEEDBACK);
      if (path === '/api/flows') return json(FLOWS);
      return json({ items: [] });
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
        <FeedbackPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('FeedbackPage', () => {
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


  it('lists feedback with the seeded-case badge and filters by tab', async () => {
    stubApi();
    mount();

    expect(
      await screen.findByText('“It told me returns take 30 days — the box says 14”'),
    ).toBeTruthy();
    expect(screen.getByText('✓ test case added')).toBeTruthy();
    expect(screen.getAllByText(/Support Assistant/).length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole('button', { name: 'Needs review' }));
    expect(screen.queryByText(/duplicate charge/)).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Happy' }));
    expect(screen.getByText(/duplicate charge/)).toBeTruthy();
  });

  it('saves the live-quality sampling settings', async () => {
    const fetchMock = stubApi();
    mount();

    fireEvent.change(await screen.findByLabelText('Grade this share of runs'), {
      target: { value: '10' },
    });
    fireEvent.change(screen.getByLabelText('Alert when quality drops'), {
      target: { value: '15' },
    });
    fireEvent.click(screen.getByText('Save settings'));

    expect(await screen.findByText('Saved.')).toBeTruthy();
    const saved = fetchMock.mock.calls.find(([, init]) => init?.method === 'PUT');
    expect(JSON.parse(String(saved?.[1]?.body))).toEqual({ sample_pct: 10, drift_delta: 0.15 });
  });
});
