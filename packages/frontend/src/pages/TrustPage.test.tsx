import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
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
      if (url.startsWith('/api/auth/me')) {
        return json({
          id: 'u1',
          email: 'a@example.com',
          name: 'Admin',
          workspace_id: 'w1',
          workspace_name: 'Acme',
          role: 'admin',
        });
      }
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
      if (url.startsWith('/api/guardrails')) return json({ items: [] });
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
  it('renders the header, setup banner, recent activity, and your rules', async () => {
    stubApi();
    mount();

    expect(screen.getByRole('heading', { name: 'Trust' })).toBeTruthy();
    expect(await screen.findByText(/isn.t set up yet/)).toBeTruthy();
    expect(screen.getByText('Recent activity')).toBeTruthy();
    expect(await screen.findByText('Your rules')).toBeTruthy();
    expect(screen.getByText('Voice & brand')).toBeTruthy();
    expect(screen.getByText('Safety & privacy')).toBeTruthy();
    expect(screen.getByText('Quality & accuracy')).toBeTruthy();
    expect(screen.getByText('What the checks did')).toBeTruthy();
    expect(screen.getByText('Wider protections')).toBeTruthy();
    expect(screen.getByText('Change history')).toBeTruthy();
  });

  it('opens the add-rule wizard from the header button (T16-18)', async () => {
    stubApi();
    mount();

    fireEvent.click(screen.getByRole('button', { name: 'Add a rule' }));
    expect(await screen.findByRole('dialog', { name: 'Add a rule' })).toBeTruthy();
    expect(screen.getByRole('radiogroup', { name: 'What kind of rule?' })).toBeTruthy();
  });
});
