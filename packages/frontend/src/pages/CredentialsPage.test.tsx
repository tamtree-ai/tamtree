import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ToastProvider } from '../components/ui';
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

function mount(initialEntries: string[] = ['/credentials']) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <MemoryRouter initialEntries={initialEntries}>
          <CredentialsPage />
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('CredentialsPage', () => {
  /* The header flip, at runtime. The source rule in `page-conformance.test.ts`
     says this page renders its own `PageHeader` and never calls `usePageHeader`;
     this says what that buys — the shell bar is left showing a breadcrumb, so
     there is exactly one `<h1>` on screen rather than two saying the same thing. */
  it('renders exactly one <h1> — the shell bar keeps its breadcrumb', async () => {
    stubApi([credential({})]);
    mount();
    await screen.findByText('Stripe');
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
  });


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
        auth_kind: 'oauth2',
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
        auth_kind: 'oauth2',
        oauth_status: 'expired',
      }),
    ]);
    mount();
    expect(await screen.findByText('Reconnect required')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Reconnect' })).toBeInTheDocument();
  });

  it('shows connect for a named OAuth type, not just type "oauth2"', async () => {
    // `google_api` (and a contributed `linkedin_api`) are auth_kind="oauth2"
    // with names of their own. Keying the UI on the type name left them with a
    // permanent em-dash and no way to connect.
    stubApi([
      credential({
        type: 'google_api',
        auth_kind: 'oauth2',
        oauth_status: 'pending',
      }),
    ]);
    mount();
    expect(await screen.findByText('Not connected')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Connect' })).toBeInTheDocument();
  });

  it('shows no OAuth affordances for a non-OAuth credential', async () => {
    stubApi([credential({ type: 'api_key', auth_kind: 'api_key' })]);
    mount();
    expect(await screen.findByText('Stripe')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Connect' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Reconnect' })).not.toBeInTheDocument();
  });

  it('shows an empty-state call to action that opens the add form', async () => {
    stubApi([]);
    mount();
    expect(await screen.findByText('No credentials yet.')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Add your first credential' }));
    expect(await screen.findByLabelText('Name')).toBeInTheDocument();
    expect(screen.queryByText('No credentials yet.')).not.toBeInTheDocument();
  });

  it('shows an error state when the list cannot load', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ error: { code: 'internal', message: 'boom' } }), {
          status: 500,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    );
    mount();
    expect(await screen.findByText(/Couldn.t load your credentials/)).toBeInTheDocument();
  });

  it('describes the selected credential type in the add form', async () => {
    stubApi([]);
    mount();
    fireEvent.click(screen.getByRole('button', { name: 'Add credential' }));
    expect(await screen.findByText('Secret token')).toBeInTheDocument();
  });

  it('surfaces a 409 delete conflict with the dependent servers, and force-deletes on confirm', async () => {
    const conflictMessage =
      '2 MCP servers use this credential (Fal.AI, Other) and would lose access. Rotate the key instead, or delete with force=true.';
    const json = (body: unknown, status = 200) =>
      Promise.resolve(
        new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } }),
      );
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith('/types')) return json({ items: types });
      if (init?.method === 'DELETE') {
        if (url.includes('force=true')) return Promise.resolve(new Response(null, { status: 204 }));
        return json({ error: { code: 'conflict', message: conflictMessage } }, 409);
      }
      return json({ items: [credential({})] });
    });
    vi.stubGlobal('fetch', fetchMock);
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Remove' }));

    expect(await screen.findByText(conflictMessage)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Delete anyway' }));

    await waitFor(() =>
      expect(fetchMock.mock.calls.some((call: unknown[]) => String(call[0]).includes('force=true'))).toBe(
        true,
      ),
    );
  });

  it('rotates a key in place via the Rotate key drawer', async () => {
    const fetchMock = stubApi([credential({})]);
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Rotate key' }));
    fireEvent.change(await screen.findByLabelText('API key'), { target: { value: 'sk-new' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save new key' }));

    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some((call: unknown[]) => {
          const init = call[1] as RequestInit | undefined;
          return String(call[0]).endsWith(credential({}).id) && init?.method === 'PUT';
        }),
      ).toBe(true),
    );
  });

  it('scrolls to and highlights the credential named by ?id=', async () => {
    const scrollSpy = vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(() => {});
    stubApi([credential({ id: 'cred-target' }), credential({ id: 'cred-other', name: 'Other' })]);
    mount(['/credentials?id=cred-target']);
    await screen.findByText('Stripe');
    await waitFor(() => expect(scrollSpy).toHaveBeenCalled());
    scrollSpy.mockRestore();
  });

  it('surfaces a create failure in the form', async () => {
    const json = (body: unknown, status = 200) =>
      Promise.resolve(
        new Response(JSON.stringify(body), {
          status,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.endsWith('/types')) return json({ items: types });
        if (init?.method === 'POST') {
          return json({ error: { code: 'validation_error', message: 'Name already used' } }, 422);
        }
        return json({ items: [] });
      }),
    );
    mount();
    fireEvent.click(screen.getByRole('button', { name: 'Add credential' }));
    fireEvent.change(await screen.findByLabelText('Name'), { target: { value: 'Stripe' } });
    fireEvent.change(screen.getByLabelText('API key'), { target: { value: 'sk-test' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save credential' }));
    expect(await screen.findByText('Name already used')).toBeInTheDocument();
  });
});
