import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import type { UsageSummary } from '../lib/budgets';
import { BudgetsPage } from './BudgetsPage';

const summary = (overrides: Partial<UsageSummary> = {}): UsageSummary => ({
  month: '2026-07',
  tokens_in: 1500,
  tokens_out: 900,
  cost_usd: '12.500000',
  cost_exact: '12.500000',
  cost_estimated: '0',
  unpriced_calls: 0,
  budget: {
    monthly_limit_usd: '100.00',
    enabled: true,
    created_at: '2026-07-01T10:00:00',
    updated_at: '2026-07-07T10:00:00',
  },
  ...overrides,
});

function stubApi(initial: UsageSummary) {
  let body = initial;
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith('/api/usage/summary')) {
      return Promise.resolve(
        new Response(JSON.stringify(body), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    if (url.endsWith('/api/budgets') && init?.method === 'PUT') {
      const payload = JSON.parse(String(init.body)) as { monthly_limit_usd: string; enabled: boolean };
      body = {
        ...body,
        budget: {
          monthly_limit_usd: payload.monthly_limit_usd,
          enabled: payload.enabled,
          created_at: '2026-07-01T10:00:00',
          updated_at: '2026-07-07T12:00:00',
        },
      };
      return Promise.resolve(
        new Response(JSON.stringify({ budget: body.budget }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    if (url.endsWith('/api/budgets') && init?.method === 'DELETE') {
      body = { ...body, budget: null };
      return Promise.resolve(new Response(null, { status: 204 }));
    }
    return Promise.resolve(new Response('{}', { status: 200 }));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/budgets']}>
        <BudgetsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  class ResizeObserverStub {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
  globalThis.ResizeObserver = ResizeObserverStub as typeof ResizeObserver;
});

afterEach(() => vi.unstubAllGlobals());

describe('BudgetsPage', () => {
  /* The header flip, at runtime. The source rule in `page-conformance.test.ts`
     says this page renders its own `PageHeader` and never calls `usePageHeader`;
     this says what that buys — the shell bar is left showing a breadcrumb, so
     there is exactly one `<h1>` on screen rather than two saying the same thing. */
  it('renders exactly one <h1> — the shell bar keeps its breadcrumb', async () => {
    stubApi(summary());
    mount();
    await screen.findByRole('heading', { name: 'Spent this month' });
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
  });


  it('shows month-to-date usage and the spend meter', async () => {
    stubApi(summary());
    mount();

    expect(await screen.findByRole('heading', { name: 'Spent this month' })).toBeTruthy();
    expect(screen.getByText('1,500')).toBeTruthy();
    expect(screen.getByText('900')).toBeTruthy();
    expect(screen.getByText('$12.50')).toBeTruthy();
    expect(screen.getByText('$12.50 of $100.00')).toBeTruthy();
    expect(screen.getByRole('meter', { name: 'Monthly spend versus budget' })).toBeTruthy();
  });

  it('shows the set-budget form when no budget exists', async () => {
    stubApi(summary({ budget: null }));
    mount();

    expect(await screen.findByLabelText('Monthly budget (USD)')).toBeTruthy();
    expect(screen.getByText('No budget yet — set one above to cap monthly spend.')).toBeTruthy();
  });

  it('saves a new monthly limit from the form', async () => {
    const fetchMock = stubApi(summary({ budget: null }));
    mount();

    const input = await screen.findByLabelText('Monthly budget (USD)');
    fireEvent.change(input, { target: { value: '250' } });
    fireEvent.click(screen.getByText('Save budget'));
    await screen.findByText('Edit budget');

    const put = fetchMock.mock.calls.find(
      ([url, init]) => String(url).endsWith('/api/budgets') && init?.method === 'PUT',
    );
    expect(put).toBeTruthy();
    expect(JSON.parse(String((put![1] as RequestInit).body))).toEqual({
      monthly_limit_usd: '250',
      enabled: true,
    });
  });

  it('clears an existing budget', async () => {
    const fetchMock = stubApi(summary());
    mount();
    fireEvent.click(await screen.findByText('Clear budget'));
    await screen.findByLabelText('Monthly budget (USD)');

    const del = fetchMock.mock.calls.find(
      ([url, init]) => String(url).endsWith('/api/budgets') && init?.method === 'DELETE',
    );
    expect(del).toBeTruthy();
  });
});
