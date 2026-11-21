import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { Ticket } from 'lucide-react';
import { MemoryRouter, Outlet } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { App } from '../App';
import { NAV_GROUPS, navGroups } from '../layouts/nav-map';
import { withPermissions } from '../test/permissions';
import {
  editorExtensions,
  extensionLanding,
  extensionRunTraceLinks,
  registerEditorExtension,
  unregisterEditorExtension,
} from './registry';

const USER = withPermissions({
  id: 'u1',
  email: 'ada@example.com',
  name: 'Ada',
  workspace_id: 'ws1',
  workspace_name: "Ada's workspace",
  role: 'owner',
});
const EDITION = { edition: 'fake-edition', features: ['fake'], ext_version: '1.1.0' };

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

/** Signed in, with the edition endpoint answering; everything else is empty. */
function stubApi(user: typeof USER = USER) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes('/api/auth/me')) return json(user);
      if (url.includes('/api/edition')) return json(EDITION);
      return json({ items: [] });
    }),
  );
}

function renderAt(path: string) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function registerFake() {
  registerEditorExtension({
    name: 'fake',
    routes: [{ path: '/fake-things', element: <h1>Fake things</h1> }],
    nav: [
      { group: 'Build', item: { to: '/fake-things', label: 'Fake things', icon: Ticket } },
      { group: 'Fake group', item: { to: '/fake-more', label: 'Fake more', icon: Ticket } },
    ],
    settingsSections: [
      { path: 'fake', label: 'Fake settings', element: <h1>Fake settings page</h1> },
    ],
    shells: [
      {
        basePath: '/fake-shell',
        layout: (
          <div>
            <p>Fake shell layout</p>
            <Outlet />
          </div>
        ),
        routes: [
          { path: '', element: <h1>Fake shell home</h1> },
          { path: 'inbox', element: <h1>Fake shell inbox</h1> },
        ],
      },
    ],
    landing: (session, edition) =>
      session.role === 'owner' && edition.features.includes('fake') ? '/fake-shell' : null,
  });
}

afterEach(() => {
  unregisterEditorExtension('fake');
  unregisterEditorExtension('fake-second');
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('the editor extension registry', () => {
  it('holds the editor’s own section and nothing else by default', () => {
    expect(editorExtensions().map((extension) => extension.name)).toEqual([
      'editor-observability',
    ]);
    expect(navGroups()).toBe(NAV_GROUPS);
  });

  it('replaces a registration of the same name', () => {
    registerEditorExtension({ name: 'fake', routes: [] });
    registerFake();
    expect(editorExtensions().filter((extension) => extension.name === 'fake')).toHaveLength(1);
  });

  it('adds nav items to the group they name, or to a new group after the editor’s', () => {
    registerFake();
    const groups = navGroups();
    const build = groups.find((group) => group.label === 'Build');
    expect(build?.items.at(-1)?.label).toBe('Fake things');
    expect(groups.at(-1)?.label).toBe('Fake group');
    // The editor's own list is not edited in place.
    expect(NAV_GROUPS.some((group) => group.label === 'Fake group')).toBe(false);
  });

  it('takes the first landing that answers', () => {
    registerEditorExtension({ name: 'fake-second', landing: () => null });
    registerFake();
    expect(extensionLanding(USER, EDITION)).toBe('/fake-shell');
    expect(extensionLanding(withPermissions({ ...USER, role: 'viewer' }), EDITION)).toBeNull();
  });
});

describe('the app with an extension registered', () => {
  it('draws a registered route inside the Studio shell, with its nav item', async () => {
    stubApi();
    registerFake();
    renderAt('/fake-things');
    expect(await screen.findByRole('heading', { name: 'Fake things' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Fake things' })).toHaveAttribute(
      'href',
      '/fake-things',
    );
    expect(screen.getByRole('link', { name: 'Settings' })).toBeInTheDocument();
  });

  it('draws a registered shell beside the Studio shell, not inside it', async () => {
    stubApi();
    registerFake();
    renderAt('/fake-shell/inbox');
    expect(await screen.findByRole('heading', { name: 'Fake shell inbox' })).toBeInTheDocument();
    expect(screen.getByText('Fake shell layout')).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Settings' })).toBeNull();
  });

  it('sends / to the registered landing page', async () => {
    stubApi();
    registerFake();
    renderAt('/');
    expect(await screen.findByRole('heading', { name: 'Fake shell home' })).toBeInTheDocument();
  });

  it('opens a registered settings section at its own URL and lists it on the hub', async () => {
    stubApi();
    registerFake();
    const first = renderAt('/settings/fake');
    expect(await screen.findByRole('heading', { name: 'Fake settings page' })).toBeInTheDocument();
    first.unmount();
    renderAt('/settings');
    expect(await screen.findByRole('link', { name: 'Fake settings' })).toHaveAttribute(
      'href',
      '/settings/fake',
    );
    expect(screen.getByRole('link', { name: 'Observability' })).toHaveAttribute(
      'href',
      '/settings/observability',
    );
  });

  it('keeps a shell behind the session gate', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () =>
        json({ error: { code: 'unauthorized', message: 'Sign in required' } }, 401),
      ),
    );
    registerFake();
    renderAt('/fake-shell');
    expect(await screen.findByRole('button', { name: 'Sign in' })).toBeInTheDocument();
  });
});

describe('the app with no extension', () => {
  it('sends / to the dashboard without asking for the edition', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) =>
      String(input).includes('/api/auth/me') ? json(USER) : json({ items: [] }),
    );
    vi.stubGlobal('fetch', fetchMock);
    renderAt('/');
    expect(await screen.findByRole('link', { name: 'Settings' })).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([input]) => String(input).includes('/api/edition'))).toBe(
      false,
    );
  });
});

describe('a session the Studio has nothing for (K7)', () => {
  // Stored as `none`, holding only what an extension's policy grants: here,
  // nothing the core knows.
  const NONE = withPermissions({ ...USER, role: 'none' });
  const NO_ACCESS = 'You have no access to this workspace';

  it('sees the no-access page, not the Studio, when no extension takes it', async () => {
    stubApi(NONE);
    renderAt('/flows');
    expect(await screen.findByText(NO_ACCESS)).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Settings' })).toBeNull();
    expect(screen.getByRole('button', { name: 'Sign out' })).toBeInTheDocument();
  });

  it('is sent from a Studio route to the extension’s landing shell', async () => {
    stubApi(NONE);
    registerFake();
    registerEditorExtension({
      name: 'fake-second',
      landing: (session) => (session.permissions.length === 0 ? '/fake-shell/inbox' : null),
    });
    renderAt('/flows');
    expect(await screen.findByRole('heading', { name: 'Fake shell inbox' })).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Settings' })).toBeNull();
  });

  it('is not sent to a landing inside the Studio shell, which would loop', async () => {
    stubApi(NONE);
    registerFake();
    registerEditorExtension({
      name: 'fake-second',
      landing: (session) => (session.permissions.length === 0 ? '/fake-things' : null),
    });
    renderAt('/');
    expect(await screen.findByText(NO_ACCESS)).toBeInTheDocument();
  });

  it('lets a `none` member with project access into the Studio', async () => {
    // A project-only member holds `read:workspace` on a project: the gate
    // reads the permission list, not the role name.
    stubApi({ ...NONE, permissions: ['read:workspace'], resource_scoped: true });
    renderAt('/flows');
    expect(await screen.findByRole('link', { name: 'Settings' })).toBeInTheDocument();
    expect(screen.queryByText(NO_ACCESS)).toBeNull();
  });
});

describe('run trace links', () => {
  afterEach(() => unregisterEditorExtension());

  it('is empty with nothing registered', async () => {
    expect(await extensionRunTraceLinks('r1')).toEqual([]);
  });

  it('collects every extension, and one rejection hides only its own links', async () => {
    registerEditorExtension({
      name: 'fake-one',
      runTraceLinks: async (runId) => [{ id: 'a', name: 'Alpha', url: `https://a/${runId}` }],
    });
    registerEditorExtension({
      name: 'fake-two',
      runTraceLinks: () => Promise.reject(new Error('down')),
    });
    registerEditorExtension({ name: 'fake-three' });
    expect(await extensionRunTraceLinks('r1')).toEqual([
      { id: 'a', name: 'Alpha', url: 'https://a/r1' },
    ]);
  });
});
