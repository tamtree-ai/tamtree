import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { SettingsPage } from './SettingsPage';

const WORKSPACE = { id: 'ws-1', name: 'Acme Support', slug: 'acme', created_at: '2026-01-01T00:00:00Z' };

const MEMBERS = {
  items: [
    {
      user_id: 'u-owner',
      email: 'owner@acme.com',
      name: 'Olivia Owner',
      role: 'owner',
      created_at: '2026-01-01T00:00:00Z',
    },
    {
      user_id: 'u-editor',
      email: 'ed@acme.com',
      name: 'Ed Editor',
      role: 'editor',
      created_at: '2026-02-01T00:00:00Z',
    },
  ],
};

function stubApi(role: string) {
  const fetchMock = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
    async (input, init) => {
      const path = String(input).replace(/^https?:\/\/[^/]+/, '').split('?')[0];
      const json = (body: unknown, status = 200) =>
        new Response(JSON.stringify(body), {
          status,
          headers: { 'Content-Type': 'application/json' },
        });
      if (path === '/api/auth/me')
        return json({
          id: 'me',
          email: 'me@acme.com',
          name: 'Me',
          workspace_id: 'ws-1',
          workspace_name: 'Acme Support',
          role,
        });
      if (path === '/api/workspaces') return json(WORKSPACE);
      if (path === '/api/workspaces/members') return json(MEMBERS);
      if (path === '/api/workspaces/invites' && init?.method === 'POST') {
        const body = JSON.parse(String(init.body)) as { email: string; role: string };
        return json(
          {
            id: 'inv-1',
            email: body.email,
            role: body.role,
            expires_at: '2026-12-01T00:00:00Z',
            accepted_at: null,
            revoked_at: null,
            created_at: '2026-07-01T00:00:00Z',
            token: 'tti_secrettoken',
          },
          201,
        );
      }
      if (path === '/api/workspaces/invites') return json({ items: [] });
      if (path === '/api/keys' && init?.method === 'POST') {
        const body = JSON.parse(String(init.body)) as { name: string; scopes: string[] };
        return json(
          {
            id: 'key-1',
            name: body.name,
            prefix: 'ttk_abcd',
            scopes: body.scopes,
            created_at: '2026-07-01T00:00:00Z',
            last_used_at: null,
            revoked_at: null,
            key: 'ttk_plaintext_secret_value',
          },
          201,
        );
      }
      if (path === '/api/keys') return json({ items: [] });
      if (path === '/api/audit') return json({ items: [], next_before: null });
      return json({ items: [] });
    },
  );
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount(role: string) {
  const fetchMock = stubApi(role);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/settings']}>
        <SettingsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return fetchMock;
}

afterEach(() => vi.unstubAllGlobals());

describe('SettingsPage', () => {
  it('shows an admin-only empty state for non-admins', async () => {
    mount('editor');
    expect(await screen.findByText('Workspace settings are admin-only.')).toBeTruthy();
    expect(screen.queryByRole('tab', { name: 'Members' })).toBeNull();
  });

  it('renders the tabs and workspace name for an admin', async () => {
    mount('admin');
    expect(await screen.findByRole('tab', { name: 'Workspace' })).toBeTruthy();
    expect(screen.getByRole('tab', { name: 'Members' })).toBeTruthy();
    expect(screen.getByRole('tab', { name: 'API keys' })).toBeTruthy();
    expect(screen.getByRole('tab', { name: 'Audit log' })).toBeTruthy();
    await waitFor(() =>
      expect((screen.getByLabelText('Name') as HTMLInputElement).value).toBe('Acme Support'),
    );
  });

  it('hides admin and owner role options from a non-owner admin', async () => {
    mount('admin');
    fireEvent.click(await screen.findByRole('tab', { name: 'Members' }));
    const select = (await screen.findByLabelText('Role for the new member')) as HTMLSelectElement;
    const options = [...select.querySelectorAll('option')].map((o) => o.textContent);
    expect(options).toEqual(['Viewer', 'Editor']);
  });

  it('offers admin and owner role options to an owner', async () => {
    mount('owner');
    fireEvent.click(await screen.findByRole('tab', { name: 'Members' }));
    const select = (await screen.findByLabelText('Role for the new member')) as HTMLSelectElement;
    const options = [...select.querySelectorAll('option')].map((o) => o.textContent);
    expect(options).toEqual(['Viewer', 'Editor', 'Admin', 'Owner']);
  });

  it('reveals an invite link exactly once after creating an invite', async () => {
    mount('admin');
    fireEvent.click(await screen.findByRole('tab', { name: 'Members' }));
    fireEvent.change(await screen.findByLabelText('Email'), {
      target: { value: 'new@acme.com' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Create invite' }));

    const code = await screen.findByText(/\/register\?invite=tti_secrettoken/);
    expect(code.textContent).toContain('/register?invite=tti_secrettoken');
    expect(screen.getByText(/shown only once/i)).toBeTruthy();
  });

  it('reveals a new API key once on the keys tab', async () => {
    mount('admin');
    fireEvent.click(await screen.findByRole('tab', { name: 'API keys' }));
    fireEvent.change(await screen.findByLabelText('Name'), {
      target: { value: 'Zapier' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Create key' }));

    expect(await screen.findByText('ttk_plaintext_secret_value')).toBeTruthy();
    expect(screen.getByText(/shown only once/i)).toBeTruthy();
  });

  it('sends the chosen scopes when creating a key', async () => {
    const fetchMock = mount('admin');
    fireEvent.click(await screen.findByRole('tab', { name: 'API keys' }));
    fireEvent.change(await screen.findByLabelText('Name'), { target: { value: 'CI key' } });
    // default scopes are run:flow, read:runs, write:flows — add admin
    fireEvent.click(screen.getByLabelText('Full access'));
    fireEvent.click(screen.getByRole('button', { name: 'Create key' }));

    await waitFor(() => {
      const post = fetchMock.mock.calls.find(
        ([url, init]) => String(url).endsWith('/api/keys') && init?.method === 'POST',
      );
      expect(post).toBeTruthy();
      expect(JSON.parse(String((post![1] as RequestInit).body)).scopes).toEqual([
        'run:flow',
        'read:runs',
        'write:flows',
        'admin',
      ]);
    });
  });
});
