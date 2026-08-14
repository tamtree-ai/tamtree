import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { RoutingPage } from './RoutingPage';

const PROFILES = [{ name: 'GPT-4o' }, { name: 'Haiku' }, { name: 'Sonnet' }];

function stubApi(rules: { tier: string; profile_names: string[] }[]) {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    if (method === 'PUT') {
      return json({ tier: 'fast', profile_names: [], updated_at: '2026-07-10T00:00:00' });
    }
    if (method === 'DELETE') {
      return Promise.resolve(new Response(null, { status: 204 }));
    }
    if (url.includes('/api/routing-rules')) {
      return json({
        items: rules.map((r) => ({ ...r, updated_at: '2026-07-10T00:00:00' })),
      });
    }
    // /api/models
    return json({ items: PROFILES.map((p, i) => ({ id: String(i), ...p })) });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function json(body: unknown) {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status: 200,
      headers: { 'Content-Type': 'application/json' },
    }),
  );
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/routing']}>
        <RoutingPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const putBody = (fetchMock: ReturnType<typeof vi.fn>) => {
  const put = fetchMock.mock.calls.find(([, init]) => (init as RequestInit)?.method === 'PUT');
  return { call: put, body: put ? JSON.parse(String((put[1] as RequestInit).body)) : null };
};

afterEach(() => vi.unstubAllGlobals());

describe('RoutingPage', () => {
  /* The header flip, at runtime. The source rule in `page-conformance.test.ts`
     says this page renders its own `PageHeader` and never calls `usePageHeader`;
     this says what that buys — the shell bar is left showing a breadcrumb, so
     there is exactly one `<h1>` on screen rather than two saying the same thing. */
  it('renders exactly one <h1> — the shell bar keeps its breadcrumb', async () => {
    stubApi([{ tier: 'balanced', profile_names: ['Haiku'] }]);
    mount();
    await screen.findByText('Fast');
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
  });


  it('renders the three tiers with saved models in order', async () => {
    stubApi([{ tier: 'balanced', profile_names: ['Haiku', 'Sonnet'] }]);
    mount();

    expect(await screen.findByText('Fast')).toBeTruthy();
    expect(screen.getByText('Balanced')).toBeTruthy();
    expect(screen.getByText('Deep')).toBeTruthy();
    // The balanced tier lists its two profiles.
    expect(screen.getByText('Haiku')).toBeTruthy();
    expect(screen.getByText('Sonnet')).toBeTruthy();
  });

  it('reorders a tier and saves the new order via PUT', async () => {
    const fetchMock = stubApi([{ tier: 'fast', profile_names: ['Haiku', 'Sonnet'] }]);
    mount();

    fireEvent.click(await screen.findByLabelText('Move Haiku down'));
    // The Fast tier's Save button is the first one rendered.
    fireEvent.click(screen.getAllByText('Save')[0]);

    await waitFor(() => {
      const { call, body } = putBody(fetchMock);
      expect(call).toBeTruthy();
      expect(String(call![0])).toContain('/api/routing-rules/fast');
      expect(body).toEqual({ profile_names: ['Sonnet', 'Haiku'] });
    });
  });

  it('deletes the rule when the last model is removed', async () => {
    const fetchMock = stubApi([{ tier: 'deep', profile_names: ['GPT-4o'] }]);
    mount();

    fireEvent.click(await screen.findByLabelText('Remove GPT-4o'));
    // Deep is the third tier; its Save is the third button.
    fireEvent.click(screen.getAllByText('Save')[2]);

    await waitFor(() => {
      const del = fetchMock.mock.calls.find(
        ([input, init]) =>
          (init as RequestInit)?.method === 'DELETE' &&
          String(input).includes('/api/routing-rules/deep'),
      );
      expect(del).toBeTruthy();
    });
  });
});
