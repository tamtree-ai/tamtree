import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { TrustPage } from './TrustPage';

function json(body: unknown) {
  return Promise.resolve(
    new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } }),
  );
}

function stubApi() {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.startsWith('/api/guardrails/judge-profile')) return json({ profile_name: null });
      if (url.startsWith('/api/guardrails/stats')) {
        return json({
          days: 7,
          actions_taken: 0,
          by_action: {},
          by_detector: {},
          detector_errors: 0,
          by_bucket: [],
        });
      }
      return json({ items: [] });
    }),
  );
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/trust']}>
        <TrustPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('TrustPage', () => {
  it('renders the header, setup banner, and recent activity', async () => {
    stubApi();
    mount();

    expect(screen.getByRole('heading', { name: 'Trust' })).toBeTruthy();
    expect(await screen.findByText(/isn.t set up yet/)).toBeTruthy();
    expect(screen.getByText('Recent activity')).toBeTruthy();
    expect(screen.getByText('The rest of this page is being built.')).toBeTruthy();
  });
});
