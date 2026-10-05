import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ToastProvider } from '../components/ui';
import { HeaderHarness } from '../test/header-harness';
import type { Credential, CredentialTypeSpec } from '../lib/credentials';
import { CredentialEditPage } from './CredentialEditPage';

const types: CredentialTypeSpec[] = [
  {
    type: 'api_key',
    display_name: 'API key',
    description: 'Secret token',
    auth_kind: 'api_key',
    fields: [
      { name: 'api_key', label: 'API key', secret: true, required: true },
      { name: 'header_name', label: 'Header name', secret: false, required: false },
    ],
  },
];

const stored: Credential = {
  id: 'cred-1',
  name: 'Stripe',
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

function stubApi(items: Credential[] = [stored], probeMessage = 'connected') {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith('/types')) return json({ items: types });
    if (url.endsWith('/test')) return json({ ok: true, message: probeMessage, latency_ms: 42 });
    if (init?.method === 'PUT') return json({ ...stored, name: 'Stripe live' });
    return json({ items });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function LocationProbe() {
  const location = useLocation();
  return <span data-testid="location">{`${location.pathname}${location.search}`}</span>;
}

function mount(id = 'cred-1', search = '') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <MemoryRouter initialEntries={[`/credentials/${id}/edit${search}`]}>
          <HeaderHarness>
            <LocationProbe />
            <Routes>
              <Route path="/credentials/:id/edit" element={<CredentialEditPage />} />
              <Route path="/credentials" element={<span>the listing</span>} />
              <Route path="/models/new" element={<span>the model form</span>} />
            </Routes>
          </HeaderHarness>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('CredentialEditPage', () => {
  it('renders exactly one <h1> — the record’s name', async () => {
    stubApi();
    mount();
    expect(await screen.findByRole('heading', { level: 1 })).toHaveTextContent('Stripe');
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
  });

  it('never shows the stored secret — the field starts empty', async () => {
    stubApi();
    mount();
    expect(await screen.findByLabelText('API key')).toHaveValue('');
    expect(screen.getByText('Saved')).toBeInTheDocument();
  });

  /* Renaming alone must not touch the secret: `PUT` replaces the whole blob,
     so sending `data` here would wipe a key nobody can retype. */
  it('sends only the name when the secret section is untouched', async () => {
    const fetchMock = stubApi();
    mount();
    fireEvent.change(await screen.findByLabelText('Name'), { target: { value: 'Stripe live' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    await waitFor(() => {
      const put = fetchMock.mock.calls.find(
        ([, init]) => (init as RequestInit | undefined)?.method === 'PUT',
      );
      expect(put).toBeDefined();
      expect(JSON.parse(String((put![1] as RequestInit).body))).toEqual({ name: 'Stripe live' });
    });
  });

  it('goes back to the page that asked for the connection, with it chosen', async () => {
    stubApi();
    mount('cred-1', '?purpose=bedrock&return_to=%2Fmodels%2Fnew');
    fireEvent.change(await screen.findByLabelText('Name'), { target: { value: 'Stripe live' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }));
    expect(await screen.findByText('the model form')).toBeTruthy();
    expect(screen.getByTestId('location').textContent).toBe('/models/new?connection=cred-1');
  });

  it('ignores a return_to that leaves the app', async () => {
    stubApi();
    mount('cred-1', '?return_to=%2F%2Fevil.example');
    fireEvent.change(await screen.findByLabelText('Name'), { target: { value: 'Stripe live' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }));
    expect(await screen.findByText('the listing')).toBeTruthy();
  });

  it('rotates the secret in place, sending the whole payload', async () => {
    const fetchMock = stubApi();
    mount();
    fireEvent.change(await screen.findByLabelText('API key'), { target: { value: 'sk-new' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    await waitFor(() => {
      const put = fetchMock.mock.calls.find(
        ([, init]) => (init as RequestInit | undefined)?.method === 'PUT',
      );
      expect(put).toBeDefined();
      expect(JSON.parse(String((put![1] as RequestInit).body))).toEqual({
        data: { api_key: 'sk-new' },
      });
    });
  });

  /* A half-filled secret is a 422 the moment it leaves — the API validates the
     replacement blob in full — so Save holds until the required rows are in. */
  it('blocks Save while a replacement is missing a required field', async () => {
    stubApi();
    mount();
    fireEvent.change(await screen.findByLabelText('Header name'), {
      target: { value: 'X-Api-Key' },
    });

    expect(screen.getByRole('button', { name: 'Save changes' })).toBeDisabled();
    expect(screen.getByText('Required to replace the secret.')).toBeInTheDocument();
  });

  it('shows the unsaved-changes bar with a Discard that resets the form', async () => {
    stubApi();
    mount();
    fireEvent.change(await screen.findByLabelText('Name'), { target: { value: 'Renamed' } });
    expect(screen.getByRole('region', { name: 'Unsaved changes' })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Discard' }));

    expect(screen.getByLabelText('Name')).toHaveValue('Stripe');
    expect(screen.queryByRole('region', { name: 'Unsaved changes' })).not.toBeInTheDocument();
  });

  it('reports a test result in the rail', async () => {
    stubApi();
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Test connection' }));
    expect(await screen.findByText('Working')).toBeInTheDocument();
    expect(screen.getByText('42 ms')).toBeInTheDocument();
    expect(screen.queryByText('connected')).not.toBeInTheDocument();
  });

  /* An AWS keys Test says whose keys they are; "Working" alone hid that. */
  it('shows what a passing test found out', async () => {
    stubApi([stored], 'connected as arn:aws:iam::123456789012:user/ci');
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Test connection' }));
    expect(await screen.findByText('Working')).toBeInTheDocument();
    expect(screen.getByText('connected as arn:aws:iam::123456789012:user/ci')).toBeInTheDocument();
  });

  /* Deleted in another tab, or a stale bookmark — a real state for a page whose
     record comes out of the listing's cache, and not one to spin on forever. */
  it('says so when the credential no longer exists', async () => {
    stubApi([]);
    mount('gone');
    expect(await screen.findByText('That credential no longer exists.')).toBeInTheDocument();
  });
});
