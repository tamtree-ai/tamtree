import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { SettingsPage } from './SettingsPage';
import { withPermissions } from '../test/permissions';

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
        return json(withPermissions({
          id: 'me',
          email: 'me@acme.com',
          name: 'Me',
          workspace_id: 'ws-1',
          workspace_name: 'Acme Support',
          role,
        }));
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
      if (path === '/api/authz/roles')
        return json({
          roles: ['viewer', 'editor', 'admin', 'owner'],
          permissions: [
            { name: 'run:flow', area: 'Runs', description: 'Start runs.', roles: ['editor', 'admin', 'owner'], api_scope: true },
            // An API-key scope an installed extension adds.
            { name: 'read:things', area: 'Things', description: 'Read things.', roles: ['viewer', 'editor', 'admin', 'owner'], api_scope: true },
          ],
        });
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

/** The sections are URLs under `/settings` now, not tabs on one page — so a
 *  test opens one by mounting at it. `/settings` itself is the card hub. */
function mount(role: string, path = '/settings') {
  const fetchMock = stubApi(role);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <SettingsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return fetchMock;
}

afterEach(() => {
  vi.unstubAllGlobals();
  egressPolicy = UNRESTRICTED_POLICY;
});

describe('SettingsPage', () => {
  it('gives the hub its own page heading', async () => {
    mount('admin');
    expect(await screen.findByRole('heading', { name: 'Settings', level: 1 })).toBeTruthy();
  });

  it('shows every hub card to an admin', async () => {
    mount('admin');
    for (const name of ['Workspace', 'Members', 'API keys', 'Code security', 'Audit log']) {
      expect(await screen.findByRole('link', { name })).toBeTruthy();
    }
    // Budgets and Observability moved here off the sidebar.
    expect(screen.getByRole('link', { name: 'Budgets' })).toHaveAttribute('href', '/budgets');
    expect(screen.getByRole('link', { name: 'Observability' })).toHaveAttribute(
      'href',
      '/settings/observability',
    );
  });

  /* A viewer still reads spend and traces; the admin surfaces are not
     offered to them at all, rather than offered and then refused. */
  it('shows a non-admin only the cards they may open', async () => {
    mount('editor');
    expect(await screen.findByRole('link', { name: 'Budgets' })).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Observability' })).toBeTruthy();
    expect(screen.queryByRole('link', { name: 'Members' })).toBeNull();
    expect(screen.queryByRole('link', { name: 'API keys' })).toBeNull();
    expect(screen.getByText('The rest of Settings is admin-only')).toBeTruthy();
  });

  it('shows the admin-only empty state when a non-admin opens a gated section', async () => {
    mount('editor', '/settings/members');
    expect(await screen.findByText('This setting is admin-only')).toBeTruthy();
  });

  it('falls back to the hub for an unknown section', async () => {
    mount('admin', '/settings/nonsense');
    expect(await screen.findByRole('link', { name: 'Members' })).toBeTruthy();
  });

  it('opens the workspace section at its own URL, under its own heading', async () => {
    mount('admin', '/settings/workspace');
    expect(await screen.findByRole('heading', { name: 'Workspace', level: 1 })).toBeTruthy();
    await waitFor(() =>
      expect((screen.getByLabelText('Name') as HTMLInputElement).value).toBe('Acme Support'),
    );
  });

  it('offers the design-reference cards', async () => {
    mount('admin');
    expect(await screen.findByRole('link', { name: 'Foundations' })).toHaveAttribute(
      'href',
      '/foundations',
    );
    expect(screen.getByRole('link', { name: 'Sample listing' })).toHaveAttribute(
      'href',
      '/foundations/list',
    );
    expect(screen.getByRole('link', { name: 'Sample form' })).toHaveAttribute(
      'href',
      '/foundations/form',
    );
  });

  it('hides admin and owner role options from a non-owner admin', async () => {
    mount('admin', '/settings/members');
    const select = (await screen.findByLabelText('Role for the new member')) as HTMLSelectElement;
    const options = [...select.querySelectorAll('option')].map((o) => o.textContent);
    expect(options).toEqual(['Viewer', 'Editor']);
  });

  it('offers admin and owner role options to an owner', async () => {
    mount('owner', '/settings/members');
    const select = (await screen.findByLabelText('Role for the new member')) as HTMLSelectElement;
    const options = [...select.querySelectorAll('option')].map((o) => o.textContent);
    expect(options).toEqual(['Viewer', 'Editor', 'Admin', 'Owner']);
  });

  it('opens the role comparison from the Members section', async () => {
    mount('admin', '/settings/members');
    fireEvent.click(await screen.findByRole('button', { name: 'Compare roles' }));
    const dialog = await screen.findByRole('dialog', { name: 'Compare roles' });
    expect(await within(dialog).findByText('Start runs.')).toBeInTheDocument();
  });

  it('reveals an invite link exactly once after creating an invite', async () => {
    mount('admin', '/settings/members');
    fireEvent.change(await screen.findByLabelText('Email'), {
      target: { value: 'new@acme.com' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Create invite' }));

    const code = await screen.findByText(/\/register\?invite=tti_secrettoken/);
    expect(code.textContent).toContain('/register?invite=tti_secrettoken');
    expect(screen.getByText(/shown only once/i)).toBeTruthy();
  });

  it('reveals a new API key once on the API keys section', async () => {
    mount('admin', '/settings/keys');
    fireEvent.change(await screen.findByLabelText('Name'), {
      target: { value: 'Zapier' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Create key' }));

    expect(await screen.findByText('ttk_plaintext_secret_value')).toBeTruthy();
    expect(screen.getByText(/shown only once/i)).toBeTruthy();
  });

  it('sends the chosen scopes when creating a key', async () => {
    const fetchMock = mount('admin', '/settings/keys');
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

  it("offers an extension's API-key scopes, grouped by area, and sends them", async () => {
    const fetchMock = mount('admin', '/settings/keys');
    fireEvent.change(await screen.findByLabelText('Name'), { target: { value: 'Things key' } });
    // The core scope in the catalogue is not offered a second time.
    expect(screen.getAllByLabelText('Run workflows')).toHaveLength(1);
    expect(await screen.findByRole('group', { name: 'Things' })).toBeInTheDocument();
    fireEvent.click(screen.getByLabelText('Read things.'));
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
        'read:things',
      ]);
    });
  });

  it('the Claude / MCP preset picks its scopes and a 30-day expiry', async () => {
    const fetchMock = mount('admin', '/settings/keys');
    fireEvent.click(await screen.findByRole('button', { name: 'Claude / MCP' }));
    expect((screen.getByLabelText('Name') as HTMLInputElement).value).toBe('Claude (MCP)');
    expect((screen.getByLabelText('Expires') as HTMLSelectElement).value).toBe('30');
    fireEvent.click(screen.getByRole('button', { name: 'Create key' }));

    await waitFor(() => {
      const post = fetchMock.mock.calls.find(
        ([url, init]) => String(url).endsWith('/api/keys') && init?.method === 'POST',
      );
      expect(post).toBeTruthy();
      const body = JSON.parse(String((post![1] as RequestInit).body));
      expect(body.scopes).toEqual([
        'read:workspace',
        'draft:flows',
        'run:flow',
        'read:runs',
        'write:skills',
        'write:credentials',
      ]);
      expect(body.expires_in_days).toBe(30);
      expect(body).not.toHaveProperty('mcp_flow_tools');
    });
  });

  it('shows the unrestricted default and no Remove button in Code security', async () => {
    mount('admin', '/settings/code');
    expect(await screen.findByText(/No bound is set yet/i)).toBeTruthy();
    expect(screen.queryByRole('button', { name: /remove restriction/i })).toBeNull();
  });

  it('sends the typed hosts and full-access choice when saving a policy', async () => {
    const fetchMock = mount('admin', '/settings/code');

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
    mount('admin', '/settings/code');
    expect(await screen.findByRole('button', { name: 'Save policy' })).toBeDisabled();
  });
});
