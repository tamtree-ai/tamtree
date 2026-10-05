import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, useLocation } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ToastProvider } from '../components/ui';
import { HeaderHarness } from '../test/header-harness';
import type { Credential, CredentialTypeSpec } from '../lib/credentials';
import { CredentialNewPage } from './CredentialNewPage';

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
    ],
  },
];

const created: Credential = {
  id: 'cred-new',
  name: 'Acme Slack',
  type: 'api_key',
  auth_kind: 'api_key',
  has_secret: true,
  created_at: '2026-07-07T10:00:00',
  updated_at: '2026-07-07T10:00:00',
};

function json(body: unknown, status = 200) {
  return Promise.resolve(
    new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } }),
  );
}

function stubApi(post: () => Promise<Response> = () => json(created, 201)) {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    if (String(input).endsWith('/types')) return json({ items: types });
    if (init?.method === 'POST') return post();
    return json({ items: [] });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function LocationProbe() {
  const location = useLocation();
  return <span data-testid="location">{`${location.pathname}${location.search}`}</span>;
}

function mount(entry = '/credentials/new') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <MemoryRouter initialEntries={[entry]}>
          <HeaderHarness>
            <LocationProbe />
            <CredentialNewPage />
          </HeaderHarness>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('CredentialNewPage', () => {
  /* The shell bar is a breadcrumb here, not a second title — `back:` on
     `usePageHeader` is what makes that true, and the page's own hero holds the
     only `<h1>`. */
  it('renders exactly one <h1>', async () => {
    stubApi();
    mount();
    await screen.findByLabelText('API key');
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
  });

  it('renders the selected type’s fields and its description', async () => {
    stubApi();
    mount();
    expect(await screen.findByLabelText('API key')).toBeInTheDocument();
    expect(screen.getByText('Secret token')).toBeInTheDocument();
  });

  /* The primary is disabled rather than absent while the form is incomplete —
     a button that materialises once you type is one you cannot find before. */
  it('keeps Save disabled until the name and every required field are filled', async () => {
    stubApi();
    mount();
    const save = await screen.findByRole('button', { name: 'Save credential' });
    expect(save).toBeDisabled();

    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Acme Slack' } });
    expect(save).toBeDisabled();

    fireEvent.change(screen.getByLabelText('API key'), { target: { value: 'sk-test' } });
    expect(save).toBeEnabled();
  });

  /* §17.13: an AWS role connection is half made on save — its External ID only
     exists now, and the role setup that hands it out is on the edit page. The
     branch reads the saved credential's type, so the reply is what is stubbed. */
  it('lands an AWS role connection on its edit page, where the role setup is', async () => {
    stubApi(() => json({ ...created, id: 'cred-role', type: 'aws_role' }, 201));
    mount();
    fireEvent.change(await screen.findByLabelText('Name'), { target: { value: 'AWS' } });
    fireEvent.change(screen.getByLabelText('API key'), { target: { value: 'x' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save credential' }));
    await waitFor(() =>
      expect(screen.getByTestId('location')).toHaveTextContent('/credentials/cred-role/edit'),
    );
  });

  it('carries what the role is for and where to return on to the setup', async () => {
    stubApi(() => json({ ...created, id: 'cred-role', type: 'aws_role' }, 201));
    mount('/credentials/new?type=api_key&purpose=bedrock&return_to=%2Fmodels%2Fnew');
    fireEvent.change(await screen.findByLabelText('Name'), { target: { value: 'AWS' } });
    fireEvent.change(screen.getByLabelText('API key'), { target: { value: 'x' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save credential' }));
    await waitFor(() =>
      expect(screen.getByTestId('location')).toHaveTextContent(
        '/credentials/cred-role/edit?purpose=bedrock&return_to=%2Fmodels%2Fnew',
      ),
    );
  });

  it('drops a return_to that leaves the app, and an unknown purpose', async () => {
    stubApi(() => json({ ...created, id: 'cred-role', type: 'aws_role' }, 201));
    mount('/credentials/new?type=api_key&purpose=s3&return_to=%2F%2Fevil.example');
    fireEvent.change(await screen.findByLabelText('Name'), { target: { value: 'AWS' } });
    fireEvent.change(screen.getByLabelText('API key'), { target: { value: 'x' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save credential' }));
    await waitFor(() =>
      expect(screen.getByTestId('location').textContent).toBe('/credentials/cred-role/edit'),
    );
  });

  it('posts the credential and lands back on the listing, highlighting the new row', async () => {
    const fetchMock = stubApi();
    mount();
    fireEvent.change(await screen.findByLabelText('Name'), { target: { value: 'Acme Slack' } });
    fireEvent.change(screen.getByLabelText('API key'), { target: { value: 'sk-test' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save credential' }));

    await waitFor(() =>
      expect(screen.getByTestId('location')).toHaveTextContent('/credentials?id=cred-new'),
    );
    const posted = fetchMock.mock.calls.find(
      ([, init]) => (init as RequestInit | undefined)?.method === 'POST',
    );
    expect(JSON.parse(String((posted?.[1] as RequestInit).body))).toEqual({
      name: 'Acme Slack',
      type: 'api_key',
      data: { api_key: 'sk-test' },
    });
  });

  it('surfaces a create failure on the page rather than navigating away', async () => {
    stubApi(() => json({ error: { code: 'validation_error', message: 'Name already used' } }, 422));
    mount();
    fireEvent.change(await screen.findByLabelText('Name'), { target: { value: 'Stripe' } });
    fireEvent.change(screen.getByLabelText('API key'), { target: { value: 'sk-test' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save credential' }));

    expect(await screen.findByText('Name already used')).toBeInTheDocument();
    expect(screen.getByTestId('location')).toHaveTextContent('/credentials/new');
  });
});
