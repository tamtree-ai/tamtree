import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';

import { useWorkspaceGuard, type SessionUser, type WorkspaceMembership } from '../lib/session';
import { permissionsFor } from '../test/permissions';
import { AppShell, WorkspaceSwitcher } from './AppShell';

// Radix Popover positions against real layout jsdom lacks — standard shims.
beforeAll(() => {
  window.HTMLElement.prototype.scrollIntoView = vi.fn();
  window.HTMLElement.prototype.hasPointerCapture = vi.fn();
  window.HTMLElement.prototype.releasePointerCapture = vi.fn();
});

const userIn = (
  workspaceId: string,
  name: string,
  role = 'owner',
  canCreate = false,
): SessionUser => ({
  id: 'u1',
  email: 'ada@example.com',
  name: 'Ada',
  workspace_id: workspaceId,
  workspace_name: name,
  role,
  permissions: permissionsFor(role),
  resource_scoped: false,
  capabilities: { can_create_workspace: canCreate },
});

const json = (body: unknown, status = 200) =>
  Promise.resolve(
    new Response(JSON.stringify(body), {
      status,
      headers: { 'Content-Type': 'application/json' },
    }),
  );

function stubApi(opts: {
  me: SessionUser;
  workspaces: WorkspaceMembership[];
  switch?: { status: number; body: unknown };
  leave?: { status: number; body: unknown };
}) {
  const fetchMock = vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.includes('/api/auth/workspaces/switch')) {
      const r = opts.switch ?? { status: 200, body: opts.me };
      return json(r.body, r.status);
    }
    if (url.includes('/api/auth/workspaces')) return json({ items: opts.workspaces });
    if (url.includes('/api/auth/me')) return json(opts.me);
    if (url.endsWith('/api/workspaces/leave')) {
      const r = opts.leave ?? { status: 200, body: opts.me };
      return json(r.body, r.status);
    }
    if (url.endsWith('/api/workspaces')) return json(opts.me, 201); // create
    return json({ items: [] });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mountSwitcher(client: QueryClient) {
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/dashboard']}>
        <WorkspaceSwitcher />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const alpha: WorkspaceMembership = { id: 'wsA', name: 'Alpha', slug: 'alpha', role: 'owner' };
const beta: WorkspaceMembership = { id: 'wsB', name: 'Beta', slug: 'beta', role: 'editor' };

describe('WorkspaceSwitcher', () => {
  it('lists memberships and shows the caller role captions', async () => {
    stubApi({ me: userIn('wsA', 'Alpha'), workspaces: [alpha, beta] });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    mountSwitcher(client);

    fireEvent.click(await screen.findByRole('button', { name: 'Switch workspace' }));
    expect(await screen.findByText('Beta')).toBeInTheDocument();
    expect(screen.getByText('Editor')).toBeInTheDocument();
    // The current workspace row is present with a role caption too.
    expect(screen.getAllByText('Alpha').length).toBeGreaterThan(0);
    expect(screen.getByText('Owner')).toBeInTheDocument();
    expect(screen.getByText('Workspace settings')).toBeInTheDocument();
  });

  it('switching calls the endpoint and clears the whole cache', async () => {
    const fetchMock = stubApi({
      me: userIn('wsA', 'Alpha'),
      workspaces: [alpha, beta],
      switch: { status: 200, body: userIn('wsB', 'Beta', 'editor') },
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const clearSpy = vi.spyOn(client, 'clear');
    mountSwitcher(client);

    fireEvent.click(await screen.findByRole('button', { name: 'Switch workspace' }));
    fireEvent.click(await screen.findByText('Beta'));

    await waitFor(() => expect(clearSpy).toHaveBeenCalled());
    const switchCall = fetchMock.mock.calls.find((call) =>
      String(call[0]).includes('/api/auth/workspaces/switch'),
    ) as unknown[] | undefined;
    expect(switchCall).toBeDefined();
    expect(JSON.parse(String((switchCall?.[1] as RequestInit).body))).toEqual({
      workspace_id: 'wsB',
    });
  });

  it('surfaces a plain message when the membership was revoked (404)', async () => {
    stubApi({
      me: userIn('wsA', 'Alpha'),
      workspaces: [alpha, beta],
      switch: { status: 404, body: { error: { code: 'not_found', message: 'nope' } } },
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const clearSpy = vi.spyOn(client, 'clear');
    mountSwitcher(client);

    fireEvent.click(await screen.findByRole('button', { name: 'Switch workspace' }));
    fireEvent.click(await screen.findByText('Beta'));

    expect(
      await screen.findByText('You no longer have access to that workspace.'),
    ).toBeInTheDocument();
    expect(clearSpy).not.toHaveBeenCalled(); // no cache wipe on a failed switch
  });

  it('a single-membership user still gets the menu', async () => {
    stubApi({ me: userIn('wsA', 'Alpha'), workspaces: [alpha] });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    mountSwitcher(client);

    fireEvent.click(await screen.findByRole('button', { name: 'Switch workspace' }));
    expect(await screen.findByText('Workspace settings')).toBeInTheDocument();
    expect(screen.queryByText('Beta')).not.toBeInTheDocument();
  });

  it('hides Workspace settings for non-admins', async () => {
    stubApi({ me: userIn('wsA', 'Alpha', 'viewer'), workspaces: [alpha] });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    mountSwitcher(client);

    fireEvent.click(await screen.findByRole('button', { name: 'Switch workspace' }));
    await screen.findByText('Viewer'); // the current-workspace role caption
    expect(screen.queryByText('Workspace settings')).not.toBeInTheDocument();
  });

  it('shows Create workspace only when the instance allows it', async () => {
    stubApi({ me: userIn('wsA', 'Alpha', 'owner', true), workspaces: [alpha] });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    mountSwitcher(client);

    fireEvent.click(await screen.findByRole('button', { name: 'Switch workspace' }));
    expect(await screen.findByText('Create workspace')).toBeInTheDocument();
  });

  it('hides Create workspace when the instance disallows it', async () => {
    stubApi({ me: userIn('wsA', 'Alpha', 'owner', false), workspaces: [alpha] });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    mountSwitcher(client);

    fireEvent.click(await screen.findByRole('button', { name: 'Switch workspace' }));
    await screen.findByText('Workspace settings');
    expect(screen.queryByText('Create workspace')).not.toBeInTheDocument();
  });

  it('creating a workspace posts and clears the cache', async () => {
    const fetchMock = stubApi({ me: userIn('wsA', 'Alpha', 'owner', true), workspaces: [alpha] });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const clearSpy = vi.spyOn(client, 'clear');
    mountSwitcher(client);

    fireEvent.click(await screen.findByRole('button', { name: 'Switch workspace' }));
    fireEvent.click(await screen.findByText('Create workspace'));
    fireEvent.change(await screen.findByLabelText('Name'), { target: { value: 'New WS' } });
    fireEvent.click(screen.getByRole('button', { name: 'Create' }));

    await waitFor(() => expect(clearSpy).toHaveBeenCalled());
    const createCall = fetchMock.mock.calls.find(
      (call) => String(call[0]).endsWith('/api/workspaces') && !String(call[0]).includes('/auth/'),
    ) as unknown[] | undefined;
    expect((createCall?.[1] as RequestInit | undefined)?.method).toBe('POST');
    expect(JSON.parse(String((createCall?.[1] as RequestInit).body))).toEqual({ name: 'New WS' });
    // The dialog closes on success (the shell stays mounted across the nav).
    await waitFor(() =>
      expect(screen.queryByRole('dialog', { name: 'Create workspace' })).not.toBeInTheDocument(),
    );
  });

  it('leaving the current workspace posts and clears the cache', async () => {
    const fetchMock = stubApi({ me: userIn('wsA', 'Alpha', 'editor'), workspaces: [alpha, beta] });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const clearSpy = vi.spyOn(client, 'clear');
    mountSwitcher(client);

    fireEvent.click(await screen.findByRole('button', { name: 'Switch workspace' }));
    fireEvent.click(await screen.findByText('Leave workspace'));

    await waitFor(() => expect(clearSpy).toHaveBeenCalled());
    const leaveCall = fetchMock.mock.calls.find((call) =>
      String(call[0]).endsWith('/api/workspaces/leave'),
    ) as unknown[] | undefined;
    expect((leaveCall?.[1] as RequestInit | undefined)?.method).toBe('POST');
  });

  it('surfaces the 409 copy when the sole owner tries to leave', async () => {
    stubApi({
      me: userIn('wsA', 'Alpha', 'owner'),
      workspaces: [alpha],
      leave: {
        status: 409,
        body: { error: { code: 'conflict', message: 'A workspace must keep at least one owner' } },
      },
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const clearSpy = vi.spyOn(client, 'clear');
    mountSwitcher(client);

    fireEvent.click(await screen.findByRole('button', { name: 'Switch workspace' }));
    fireEvent.click(await screen.findByText('Leave workspace'));

    expect(
      await screen.findByText('A workspace must keep at least one owner'),
    ).toBeInTheDocument();
    expect(clearSpy).not.toHaveBeenCalled(); // no cache wipe on a failed leave
  });
});

// -- sidebar active state ------------------------------------------------------

function mountShell(path: string) {
  stubApi({ me: userIn('wsA', 'Alpha'), workspaces: [alpha] });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <AppShell />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const current = (name: string) =>
  screen.getByRole('link', { name }).getAttribute('aria-current');

describe('AppShell sidebar', () => {
  afterEach(() => localStorage.clear());

  /* Observability used to be a rail entry of its own, carved back out of
     Settings by `excludes`. It is a Settings card now, so the one entry covers
     every `/settings/*` page — including its own. */
  it('marks Settings on /settings/observability', async () => {
    mountShell('/settings/observability');
    expect(await screen.findByRole('link', { name: 'Settings' })).toBeInTheDocument();
    expect(current('Settings')).toBe('page');
    expect(screen.queryByRole('link', { name: 'Observability' })).toBeNull();
  });

  it('still marks Settings on /settings and its other children', async () => {
    mountShell('/settings/members');
    await screen.findByRole('link', { name: 'Settings' });
    expect(current('Settings')).toBe('page');
  });

  it('opens Overview and Build but folds Quality and Connect on a first visit', async () => {
    mountShell('/dashboard');
    expect(await screen.findByRole('link', { name: 'Home' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Workflows' })).toBeInTheDocument();
    // Trust moved into Build, so it is always visible now.
    expect(screen.getByRole('link', { name: 'Trust' })).toBeInTheDocument();
    for (const group of ['Advanced', 'Quality', 'Connect']) {
      expect(screen.getByRole('button', { name: group })).toHaveAttribute(
        'aria-expanded',
        'false',
      );
    }
    expect(screen.queryByRole('link', { name: 'Evaluations' })).toBeNull();
    expect(screen.queryByRole('link', { name: 'Personas' })).toBeNull();
    expect(screen.queryByRole('link', { name: 'Tools & MCP' })).toBeNull();
  });

  /* Overview and Build are where the work is: always open, with no control to
     close them and nothing remembered about them. */
  it('gives Overview and Build no toggle at all', async () => {
    mountShell('/dashboard');
    await screen.findByRole('link', { name: 'Home' });
    expect(screen.queryByRole('button', { name: 'Overview' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Build' })).toBeNull();
  });

  it('keeps Overview and Build open even against stored state claiming otherwise', async () => {
    localStorage.setItem('tamtree.nav.collapsed', JSON.stringify(['Overview', 'Build']));
    mountShell('/dashboard');
    expect(await screen.findByRole('link', { name: 'Home' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Workflows' })).toBeInTheDocument();
  });

  it('toggles a foldable group and remembers it', async () => {
    const view = mountShell('/dashboard');
    fireEvent.click(await screen.findByRole('button', { name: 'Connect' }));
    expect(screen.getByRole('link', { name: 'Models' })).toBeInTheDocument();

    view.unmount();
    mountShell('/dashboard');
    expect(await screen.findByRole('link', { name: 'Models' })).toBeInTheDocument();

    // And back the other way, which must be remembered too.
    fireEvent.click(screen.getByRole('button', { name: 'Connect' }));
    expect(screen.queryByRole('link', { name: 'Models' })).toBeNull();
  });

  /* A fold is the user's standing answer: it holds on the routes inside that
     group too. An earlier cut auto-unfolded the active group *and wrote it
     back*, so folding Connect while working inside Connect lasted until the
     next reload. */
  it('keeps a folded group folded on a route inside it', async () => {
    localStorage.setItem('tamtree.nav.collapsed', JSON.stringify(['Advanced', 'Connect']));
    mountShell('/models');
    await screen.findByRole('link', { name: 'Settings' });
    expect(screen.getByRole('button', { name: 'Connect' })).toHaveAttribute(
      'aria-expanded',
      'false',
    );
    expect(screen.queryByRole('link', { name: 'Models' })).toBeNull();
    // And nothing was written back over the stored choice.
    expect(JSON.parse(localStorage.getItem('tamtree.nav.collapsed')!)).toEqual([
      'Advanced',
      'Connect',
    ]);
  });

  it('unfolds on demand while on a route inside the group, and holds the fold after', async () => {
    localStorage.setItem('tamtree.nav.collapsed', JSON.stringify(['Connect']));
    const view = mountShell('/models');
    fireEvent.click(await screen.findByRole('button', { name: 'Connect' }));
    expect(current('Models')).toBe('page');

    fireEvent.click(screen.getByRole('button', { name: 'Connect' }));
    expect(screen.queryByRole('link', { name: 'Models' })).toBeNull();
    view.unmount();
    mountShell('/models');
    await screen.findByRole('link', { name: 'Settings' });
    expect(screen.queryByRole('link', { name: 'Models' })).toBeNull();
  });
});

// -- phase-4 T4.1: the editor shell -------------------------------------------

const rail = () => document.querySelector('aside');

describe('AppShell shell modes', () => {
  it('gives every ordinary route the full rail and the header row', async () => {
    mountShell('/flows');
    await screen.findByRole('link', { name: 'Workflows' });
    expect(rail()).toHaveAttribute('data-shell-mode', 'full');
    expect(rail()?.className).toContain('w-(--rail-w)');
    // The header's own global controls, which the editor route gives up.
    expect(screen.getByRole('link', { name: /Help/ })).toBeInTheDocument();
    expect(screen.getByText('Search flows, agents, runs…')).toBeInTheDocument();
  });

  it('collapses the rail to icons and drops the header row inside the editor', async () => {
    mountShell('/flows/flow-1/edit');
    await screen.findByRole('link', { name: 'Workflows' });
    expect(rail()).toHaveAttribute('data-shell-mode', 'editor');
    expect(rail()?.className).toContain('w-(--rail-w-collapsed)');
    // Gone with the header — the editor's own toolbar carries them now (T4.2).
    expect(screen.queryByRole('link', { name: /Help/ })).not.toBeInTheDocument();
    expect(screen.queryByText('Search flows, agents, runs…')).not.toBeInTheDocument();
  });

  it('keeps every destination reachable and named while collapsed', async () => {
    // The whole point of an icon rail over a hidden one: you can still get
    // anywhere, and a screen reader still hears where. `Personas` earns its
    // place in this list: it sits in Advanced, which is folded by default, and
    // the collapsed rail has no chevron to unfold it — so the fold is ignored
    // here rather than stranding half the rail.
    mountShell('/flows/flow-1/edit');
    for (const label of ['Home', 'Runs', 'Workflows', 'Agents', 'Personas', 'Settings']) {
      expect(screen.getByRole('link', { name: label })).toBeInTheDocument();
    }
    // Active state survives the collapse — it is how you know where you are.
    expect(current('Workflows')).toBe('page');
  });

  it('folds the user block into the avatar, which signs out, while collapsed', async () => {
    mountShell('/flows/flow-1/edit');
    expect(await screen.findByRole('button', { name: /Ada — sign out/ })).toBeInTheDocument();
  });

  it('leaves the editor shell behind when the route does', async () => {
    // The mode is the route's, not a sticky flag — navigating out has to
    // restore the rail even though nothing calls `useShellMode(null)`.
    const { unmount } = mountShell('/flows/flow-1/edit');
    await screen.findByRole('link', { name: 'Workflows' });
    expect(rail()).toHaveAttribute('data-shell-mode', 'editor');
    unmount();
    mountShell('/flows/flow-1');
    await screen.findByRole('link', { name: 'Workflows' });
    expect(rail()).toHaveAttribute('data-shell-mode', 'full');
  });
});

// -- WM6 multi-tab guard -------------------------------------------------------

function GuardHarness() {
  useWorkspaceGuard();
  return null;
}

function mountGuard(client: QueryClient) {
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/flows']}>
        <GuardHarness />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('useWorkspaceGuard', () => {
  it('does not clear on the initial load', () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    client.setQueryData(['session'], userIn('wsA', 'Alpha'));
    const clearSpy = vi.spyOn(client, 'clear');
    mountGuard(client);
    expect(clearSpy).not.toHaveBeenCalled();
  });

  it('clears when the session workspace changes A→B (another tab switched)', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    client.setQueryData(['session'], userIn('wsA', 'Alpha'));
    const clearSpy = vi.spyOn(client, 'clear');
    mountGuard(client);

    act(() => {
      client.setQueryData(['session'], userIn('wsB', 'Beta', 'editor'));
    });
    await waitFor(() => expect(clearSpy).toHaveBeenCalledTimes(1));
  });

  it('does not clear on a logout (workspace → null)', () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    client.setQueryData(['session'], userIn('wsA', 'Alpha'));
    const clearSpy = vi.spyOn(client, 'clear');
    mountGuard(client);

    act(() => {
      client.setQueryData(['session'], null);
    });
    expect(clearSpy).not.toHaveBeenCalled();
  });
});
