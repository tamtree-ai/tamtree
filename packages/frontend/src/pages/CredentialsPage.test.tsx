import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { Credential, CredentialTypeSpec } from '../lib/credentials';
import { CredentialsPage } from './CredentialsPage';

const types: CredentialTypeSpec[] = [
  {
    type: 'api_key',
    display_name: 'API key',
    description: 'Secret token',
    auth_kind: 'api_key',
    fields: [{ name: 'api_key', label: 'API key', secret: true, required: true }],
  },
  {
    type: 'oauth2',
    display_name: 'OAuth2',
    description: 'OAuth flow',
    auth_kind: 'oauth2',
    fields: [
      { name: 'client_id', label: 'Client ID', secret: false, required: true },
      { name: 'client_secret', label: 'Client secret', secret: true, required: true },
      { name: 'authorize_url', label: 'Authorize URL', secret: false, required: true },
      { name: 'token_url', label: 'Token URL', secret: false, required: true },
    ],
  },
];

const credential = (overrides: Partial<Credential>): Credential => ({
  id: '01980000-0000-7000-8000-000000000002',
  name: 'Stripe',
  type: 'api_key',
  has_secret: true,
  created_at: '2026-07-07T10:00:00',
  updated_at: '2026-07-07T10:00:00',
  ...overrides,
});

function stubApi(items: Credential[]) {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith('/types')) {
      return Promise.resolve(
        new Response(JSON.stringify({ items: types }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    if (url.endsWith('/test')) {
      return Promise.resolve(
        new Response(JSON.stringify({ ok: true, message: 'stored', latency_ms: 0 }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    if (init?.method === 'POST') {
      return Promise.resolve(
        new Response(JSON.stringify(credential({ name: 'New key' })), {
          status: 201,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    return Promise.resolve(
      new Response(JSON.stringify({ items }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/credentials']}>
        <CredentialsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('CredentialsPage', () => {
  it('lists saved credentials without showing secrets', async () => {
    stubApi([credential({})]);
    mount();
    expect(await screen.findByText('Stripe')).toBeInTheDocument();
    expect(screen.getByText('Saved')).toBeInTheDocument();
    expect(screen.queryByText('sk-')).not.toBeInTheDocument();
  });

  it('opens the add form', async () => {
    stubApi([]);
    mount();
    fireEvent.click(screen.getByRole('button', { name: 'Add credential' }));
    expect(await screen.findByLabelText('Name')).toBeInTheDocument();
  });

  it('shows connect for pending OAuth credentials', async () => {
    stubApi([
      credential({
        type: 'oauth2',
        oauth_status: 'pending',
      }),
    ]);
    mount();
    expect(await screen.findByText('Not connected')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Connect' })).toBeInTheDocument();
  });

  it('shows reconnect for expired OAuth credentials', async () => {
    stubApi([
      credential({
        type: 'oauth2',
        oauth_status: 'expired',
      }),
    ]);
    mount();
    expect(await screen.findByText('Reconnect required')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Reconnect' })).toBeInTheDocument();
  });
});
