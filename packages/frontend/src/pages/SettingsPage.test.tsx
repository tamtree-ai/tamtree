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
      if (path === '/api/code-egress-policy') {
        if (init?.method === 'PUT') {
          const body = JSON.parse(String(init.body)) as {
            allowed_hosts: string[];
            allow_full: boolean;
          };
          egressPolicy = {
            restricted: true,
            allowed_hosts: body.allowed_hosts,
            allow_full: body.allow_full,
            updated_at: '2026-07-21T00:00:00Z',
            updated_by: 'u-owner',
          };
          return json(egressPolicy);
        }
        if (init?.method === 'DELETE') {
          egressPolicy = UNRESTRICTED_POLICY;
          return new Response(null, { status: 204 });
        }
        return json(egressPolicy);
      }
      return json({ items: [] });
    },
  );
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

const UNRESTRICTED_POLICY = {
  restricted: false,
  allowed_hosts: [] as string[],
  allow_full: true,
  updated_at: null as string | null,
  updated_by: null as string | null,
};
// Per-mount policy state so PUT/DELETE round-trip through the stub like the API.
let egressPolicy: typeof UNRESTRICTED_POLICY = UNRESTRICTED_POLICY;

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

// Radix Tabs (task 6.1) switches on mousedown, not click — a bare
// fireEvent.click never dispatches mousedown.
async function selectTab(name: string) {
  const tab = await screen.findByRole('tab', { name });
  fireEvent.mouseDown(tab, { button: 0 });
  fireEvent.click(tab);
}

afterEach(() => {
  vi.unstubAllGlobals();
  egressPolicy = UNRESTRICTED_POLICY;
});

describe('SettingsPage', () => {
  it('shows an admin-only empty state for non-admins', async () => {
    mount('editor');
    // Now an EmptyState title, which takes no trailing period.
    expect(await screen.findByText('Workspace settings are admin-only')).toBeTruthy();
    expect(screen.queryByRole('tab', { name: 'Members' })).toBeNull();
  });

  it('renders the tabs and workspace name for an admin', async () => {
    mount('admin');
    expect(await screen.findByRole('tab', { name: 'Workspace' })).toBeTruthy();
    expect(screen.getByRole('tab', { name: 'Members' })).toBeTruthy();
    expect(screen.getByRole('tab', { name: 'API keys' })).toBeTruthy();
    expect(screen.getByRole('tab', { name: 'Code security' })).toBeTruthy();
    expect(screen.getByRole('tab', { name: 'Audit log' })).toBeTruthy();
    await waitFor(() =>
      expect((screen.getByLabelText('Name') as HTMLInputElement).value).toBe('Acme Support'),
    );
  });

  it('hides admin and owner role options from a non-owner admin', async () => {
    mount('admin');
    await selectTab('Members');
    const select = (await screen.findByLabelText('Role for the new member')) as HTMLSelectElement;
    const options = [...select.querySelectorAll('option')].map((o) => o.textContent);
    expect(options).toEqual(['Viewer', 'Editor']);
  });

  it('offers admin and owner role options to an owner', async () => {
    mount('owner');
    await selectTab('Members');
    const select = (await screen.findByLabelText('Role for the new member')) as HTMLSelectElement;
    const options = [...select.querySelectorAll('option')].map((o) => o.textContent);
    expect(options).toEqual(['Viewer', 'Editor', 'Admin', 'Owner']);
  });

  it('reveals an invite link exactly once after creating an invite', async () => {
    mount('admin');
    await selectTab('Members');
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
    await selectTab('API keys');
    fireEvent.change(await screen.findByLabelText('Name'), {
      target: { value: 'Zapier' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Create key' }));

    expect(await screen.findByText('ttk_plaintext_secret_value')).toBeTruthy();
    expect(screen.getByText(/shown only once/i)).toBeTruthy();
  });

  it('sends the chosen scopes when creating a key', async () => {
    const fetchMock = mount('admin');
    await selectTab('API keys');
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

  it('shows the unrestricted default and no Remove button on the Code security tab', async () => {
    mount('admin');
    await selectTab('Code security');
    expect(await screen.findByText(/No bound is set yet/i)).toBeTruthy();
    expect(screen.queryByRole('button', { name: /remove restriction/i })).toBeNull();
  });

  it('sends the typed hosts and full-access choice when saving a policy', async () => {
    const fetchMock = mount('admin');
    await selectTab('Code security');

    fireEvent.click(await screen.findByLabelText(/allow full internet access/i));
    fireEvent.change(screen.getByLabelText('Allowed websites'), {
      target: { value: 'api.example.com\nhooks.slack.com' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Save policy' }));

    await waitFor(() => {
      const put = fetchMock.mock.calls.find(
        ([url, init]) =>
          String(url).endsWith('/api/code-egress-policy') && init?.method === 'PUT',
      );
      expect(put).toBeTruthy();
      const body = JSON.parse(String((put![1] as RequestInit).body));
      expect(body).toEqual({
        allowed_hosts: ['api.example.com', 'hooks.slack.com'],
        allow_full: false,
      });
    });
    // After the round-trip the state flips to "restricted".
    expect(await screen.findByText(/A bound is set/i)).toBeTruthy();
  });

  it('save is disabled until something is edited', async () => {
    mount('admin');
    await selectTab('Code security');
    expect(await screen.findByRole('button', { name: 'Save policy' })).toBeDisabled();
  });
});
