import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';

import { PricingPanel } from './PricingPanel';

const BOOK = {
  items: [
    {
      id: 'p-1',
      provider: 'anthropic',
      model: 'claude-sonnet-4.5',
      input_per_1k: '0.003000',
      output_per_1k: '0.015000',
      source: 'operator' as const,
      updated_at: '2026-09-01T00:00:00Z',
    },
  ],
};

const UNPRICED = {
  window_days: 30,
  items: [
    {
      provider: 'openrouter',
      model: 'meta-llama/llama-3.3-70b',
      calls: 6,
      tokens_in: 464710,
      tokens_out: 12000,
      last_seen_at: '2026-09-05T00:00:00Z',
    },
  ],
};

function stubApi(overrides: { unpriced?: typeof UNPRICED } = {}) {
  const posted: unknown[] = [];
  const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
    async (input, init) => {
      const path = String(input)
        .replace(/^https?:\/\/[^/]+/, '')
        .split('?')[0];
      const json = (body: unknown, status = 200) =>
        new Response(JSON.stringify(body), {
          status,
          headers: { 'Content-Type': 'application/json' },
        });
      if (path === '/api/models/pricing/unpriced') return json(overrides.unpriced ?? UNPRICED);
      if (path === '/api/models/pricing' && init?.method === 'POST') {
        posted.push(JSON.parse(String(init.body)));
        return json({ ...BOOK.items[0], id: 'p-2' }, 201);
      }
      if (path === '/api/models/pricing') return json(BOOK);
      throw new Error(`unstubbed ${path}`);
    },
  );
  vi.stubGlobal('fetch', fetchMock);
  return posted;
}

function renderPanel() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <PricingPanel />
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

it('lists the models nothing could price', async () => {
  stubApi();
  renderPanel();
  expect(await screen.findByText('meta-llama/llama-3.3-70b')).toBeTruthy();
  // The count is the actionable part — "6 calls" is what the dashboard's
  // unpriced number is made of.
  expect(screen.getByText('6')).toBeTruthy();
});

it('says so plainly when nothing is unpriced', async () => {
  stubApi({ unpriced: { window_days: 30, items: [] } });
  renderPanel();
  expect(await screen.findByText(/Everything this workspace ran has a price/)).toBeTruthy();
});

it('prefills the add form from an unpriced model', async () => {
  stubApi();
  renderPanel();
  fireEvent.click(await screen.findByRole('button', { name: 'Add a price' }));
  await waitFor(() => {
    expect((screen.getByLabelText('Provider') as HTMLInputElement).value).toBe('openrouter');
    expect((screen.getByLabelText('Model') as HTMLInputElement).value).toBe(
      'meta-llama/llama-3.3-70b',
    );
  });
});

it('sends rates as strings, never as parsed numbers', async () => {
  // A rate lands in a `numeric` column; round-tripping it through a float is
  // how a price book quietly stops matching the provider's own rate card.
  const posted = stubApi();
  renderPanel();
  fireEvent.click(await screen.findByRole('button', { name: 'Add a price' }));
  fireEvent.change(screen.getByLabelText('Input / 1K'), { target: { value: '0.0000015' } });
  fireEvent.change(screen.getByLabelText('Output / 1K'), { target: { value: '0.0000060' } });
  fireEvent.click(screen.getByRole('button', { name: 'Add rate' }));
  await waitFor(() => expect(posted).toHaveLength(1));
  expect(posted[0]).toEqual({
    provider: 'openrouter',
    model: 'meta-llama/llama-3.3-70b',
    input_per_1k: '0.0000015',
    output_per_1k: '0.0000060',
  });
});

it('shows a rate per 1K rather than a cost', async () => {
  stubApi();
  renderPanel();
  // `formatUsd` would round this to `$0.00`; a rate is not a cost.
  expect(await screen.findByText('$0.003 / 1K')).toBeTruthy();
  expect(screen.getByText('$0.015 / 1K')).toBeTruthy();
});

it('says which rates are the operator\'s own and which the catalog refreshes', async () => {
  // The distinction is not cosmetic: a "Yours" rate makes a figure exact and
  // survives a refresh; a public one keeps it an estimate and gets overwritten.
  stubApi();
  renderPanel();
  expect(await screen.findByText('Yours')).toBeTruthy();
});
