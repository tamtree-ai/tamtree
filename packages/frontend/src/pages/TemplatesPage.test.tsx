import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { CatalogEntry } from '../lib/templates';
import { TemplatesPage } from './TemplatesPage';

function entry(overrides: Partial<CatalogEntry> = {}): CatalogEntry {
  return {
    id: 'official/support-crew',
    name: 'support-crew',
    version: '0.1.0',
    title: 'Support crew',
    description: 'A friendly support crew.',
    summary: '',
    category: 'customer-support',
    integrations: ['slack'],
    primitives: ['crew'],
    tags: [],
    author: { name: 'Tamtree', url: null },
    license: null,
    homepage: null,
    trust: 'official',
    requires: { credentials: [], models: [], plugins: [], mcp: [], knowledge: [] },
    readiness: 'ready',
    missing: [],
    shape: null,
    setup_minutes: 5,
    package_url: 'support-crew',
    stats: null,
    ...overrides,
  };
}

const CATALOG = {
  items: [
    entry(),
    entry({
      id: 'official/data-stamper',
      name: 'data-stamper',
      title: 'Data stamper',
      description: 'Stamps documents.',
      category: 'operations',
      integrations: ['s3'],
      readiness: 'needs-setup',
      missing: [{ kind: 'credentials', detail: "needs an 'aws_s3' credential" }],
      setup_minutes: 8,
    }),
  ],
};

const INSPECTION = {
  name: 'support-crew',
  version: '0.1.0',
  description: 'A friendly support crew.',
  resources: [
    { kind: 'Flow', name: 'support-crew', display_name: 'Support crew' },
    { kind: 'Skill', name: 'escalation-basics', display_name: 'Escalation basics' },
  ],
  credentials: [{ slot: 'support_inbox', type: 'slack' }],
  models: [{ slot: 'chat_default', capability: 'chat' }],
  plugins: [],
  security: {
    skills_scanned_async: ['escalation-basics'],
    code_nodes: ['support-crew/code-1'],
    tools_expected: ['send_slack_message'],
    policies_installed_as_advisory: [],
  },
};

const IMPORT_RESULT = {
  install_id: 'install-1',
  flows: { 'support-crew': 'flow-9' },
  agents: { 'support-agent': 'agent-1' },
  skills: { 'escalation-basics': 'skill-1' },
  personas: {},
  knowledge_bases: {},
  policies: {},
};

const INSTALLS = {
  items: [
    {
      id: 'install-1',
      package_name: 'support-crew',
      package_version: '0.1.0',
      source_kind: 'gallery',
      source_ref: 'support-crew',
      imported_by_name: 'Ada Lovelace',
      created_at: '2026-08-01T10:00:00Z',
      resource_count: 2,
    },
  ],
};

const INSTALL_DETAIL = {
  ...INSTALLS.items[0],
  resources: [
    {
      kind: 'Flow',
      slug: 'support-crew',
      resource_id: 'flow-9',
      display_name: 'Support crew',
      exists: true,
    },
    {
      kind: 'Skill',
      slug: 'escalation-basics',
      resource_id: 'skill-1',
      display_name: null,
      exists: false,
    },
  ],
};

const CREDENTIALS = {
  items: [
    {
      id: 'cred-slack',
      name: 'Team Slack',
      type: 'slack',
      has_secret: true,
      created_at: '2026-07-01T10:00:00',
      updated_at: '2026-07-01T10:00:00',
    },
    {
      id: 'cred-http',
      name: 'Internal API',
      type: 'http_header',
      has_secret: true,
      created_at: '2026-07-01T10:00:00',
      updated_at: '2026-07-01T10:00:00',
    },
  ],
};

const PROFILES = {
  items: [
    {
      id: 'prof-1',
      name: 'Default chat model',
      provider: 'openai',
      model: 'gpt-x',
      params: {},
      is_default: true,
      modality: 'chat',
      has_credential: true,
      created_at: '2026-07-01T10:00:00',
      updated_at: '2026-07-01T10:00:00',
    },
  ],
};

function stubTemplatesApi(
  overrides: Partial<
    Record<'catalog' | 'inspect' | 'import' | 'installs' | 'installDetail', () => Response>
  > = {},
) {
  const json = (body: unknown, status = 200) =>
    new Response(JSON.stringify(body), {
      status,
      headers: { 'Content-Type': 'application/json' },
    });
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input).split('?')[0];
    if (path.endsWith('/api/templates/catalog'))
      return Promise.resolve(overrides.catalog ? overrides.catalog() : json(CATALOG));
    if (path.endsWith('/api/templates/inspect') && init?.method === 'POST')
      return Promise.resolve(overrides.inspect ? overrides.inspect() : json(INSPECTION));
    if (path.endsWith('/api/templates/import') && init?.method === 'POST')
      return Promise.resolve(overrides.import ? overrides.import() : json(IMPORT_RESULT, 201));
    if (path.endsWith('/api/templates/installs'))
      return Promise.resolve(overrides.installs ? overrides.installs() : json({ items: [] }));
    if (/\/api\/templates\/installs\/[^/]+$/.test(path))
      return Promise.resolve(
        overrides.installDetail ? overrides.installDetail() : json(INSTALL_DETAIL),
      );
    if (path.endsWith('/api/credentials')) return Promise.resolve(json(CREDENTIALS));
    if (path.endsWith('/api/models')) return Promise.resolve(json(PROFILES));
    return Promise.resolve(json({ items: [] }));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

afterEach(() => vi.unstubAllGlobals());

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/templates']}>
        <TemplatesPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('TemplatesPage catalog', () => {
  /* The header flip, at runtime. The source rule in `page-conformance.test.ts`
     says this page renders its own `PageHeader` and never calls `usePageHeader`;
     this says what that buys — the shell bar is left showing a breadcrumb, so
     there is exactly one `<h1>` on screen rather than two saying the same thing. */
  it('renders exactly one <h1> — the shell bar keeps its breadcrumb', async () => {
    stubTemplatesApi();
    renderPage();
    await screen.findByText('Support crew');
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
  });

  it('lists catalog entries by their human title, never the slug, with an Install action each', async () => {
    stubTemplatesApi();
    renderPage();

    expect(await screen.findByText('Support crew')).toBeTruthy();
    expect(screen.getByText('Data stamper')).toBeTruthy();
    expect(screen.getByText('A friendly support crew.')).toBeTruthy();
    expect(screen.getAllByRole('button', { name: 'Install' })).toHaveLength(2);
  });

  it('shows the readiness line in words, not colour alone', async () => {
    stubTemplatesApi();
    renderPage();

    await screen.findByText('Support crew');
    // "Ready to install" also names the stat tile — the card's own footer
    // line is the second occurrence.
    expect(screen.getAllByText('Ready to install')).toHaveLength(2);
    expect(screen.getByText(/Needs setup — needs an 'aws_s3' credential/)).toBeTruthy();
  });

  it('shows the empty-workspace state when the instance ships no templates', async () => {
    stubTemplatesApi({ catalog: () => new Response(JSON.stringify({ items: [] }), { status: 200 }) });
    renderPage();

    expect(await screen.findByText('No templates on this instance yet.')).toBeTruthy();
  });

  it('shows a distinct empty-filter state, with Clear filters, when search matches nothing', async () => {
    stubTemplatesApi();
    renderPage();
    await screen.findByText('Support crew');

    fireEvent.change(screen.getByLabelText('Search templates'), {
      target: { value: 'nothing matches this' },
    });

    expect(await screen.findByText('No templates match these filters.')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Clear filters' }));
    expect(await screen.findByText('Support crew')).toBeTruthy();
  });

  it('narrows the grid by the readiness filter', async () => {
    stubTemplatesApi();
    renderPage();
    await screen.findByText('Support crew');

    fireEvent.click(screen.getByRole('button', { name: /Filters/ }));
    fireEvent.pointerDown(screen.getByRole('button', { name: 'Readiness' }), {
      button: 0,
      pointerType: 'mouse',
    });
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Needs setup' }));

    await waitFor(() => expect(screen.queryByText('Support crew')).not.toBeInTheDocument());
    expect(screen.getByText('Data stamper')).toBeTruthy();
  });
});

describe('TemplatesPage import wizard', () => {
  it('gates install on slot bindings, filters credentials by type, and posts the mappings', async () => {
    const fetchMock = stubTemplatesApi();
    renderPage();

    fireEvent.click((await screen.findAllByRole('button', { name: 'Install' }))[0]!);

    // inspect result: contents + plain-language security notes
    expect(await screen.findByText('Flow: Support crew')).toBeTruthy();
    expect(screen.getByText(/security-scanned after install/)).toBeTruthy();
    expect(screen.getByText(/code steps \(support-crew\/code-1\)/)).toBeTruthy();
    expect(screen.getByText(/used tools \(send_slack_message\)/)).toBeTruthy();

    // install stays disabled until every credential + model slot is bound
    const install = screen.getByRole('button', { name: 'Install as drafts' });
    expect(install.hasAttribute('disabled')).toBe(true);

    // the credential select only offers credentials of the slot's type
    const credentialSelect = screen.getByLabelText(/support_inbox/);
    expect(screen.getByRole('option', { name: 'Team Slack' })).toBeTruthy();
    expect(screen.queryByRole('option', { name: 'Internal API' })).toBeNull();

    fireEvent.change(credentialSelect, { target: { value: 'cred-slack' } });
    expect(install.hasAttribute('disabled')).toBe(true);
    fireEvent.change(screen.getByLabelText(/chat_default/), { target: { value: 'prof-1' } });
    expect(install.hasAttribute('disabled')).toBe(false);

    fireEvent.click(install);

    // the import body carries the source and both slot maps
    await waitFor(() => {
      const post = fetchMock.mock.calls.find(
        ([url, init]) =>
          String(url).endsWith('/api/templates/import') &&
          (init as RequestInit | undefined)?.method === 'POST',
      );
      expect(post).toBeTruthy();
      expect(JSON.parse(String((post![1] as RequestInit).body))).toEqual({
        gallery: 'support-crew',
        credentials: { support_inbox: 'cred-slack' },
        models: { chat_default: 'prof-1' },
        // H9: this fixture's package reaches nothing, so no confirmation was
        // asked for — and the flag says so honestly rather than being omitted.
        acknowledged_grants: false,
      });
    });

    // success screen links to the installed draft on the canvas
    expect(await screen.findByText('Template installed')).toBeTruthy();
    const link = screen.getByRole('link', { name: /Open “support-crew” on the canvas/ });
    expect(link.getAttribute('href')).toBe('/flows/flow-9/edit');
    expect(screen.getByRole('button', { name: 'View package' })).toBeTruthy();
  });

  it('surfaces an inspect refusal in plain language', async () => {
    stubTemplatesApi({
      inspect: () =>
        new Response(
          JSON.stringify({
            error: {
              code: 'plugin_missing',
              message: 'the template needs plugins this instance does not have',
              detail: ['tamtree-guardrails'],
            },
          }),
          { status: 422, headers: { 'Content-Type': 'application/json' } },
        ),
    });
    renderPage();

    fireEvent.click((await screen.findAllByRole('button', { name: 'Install' }))[0]!);

    expect(
      await screen.findByText(/the template needs plugins this instance does not have/),
    ).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Install as drafts' })?.hasAttribute('disabled')).toBe(
      true,
    );
  });

  it('imports from a URL through the source dialog', async () => {
    const fetchMock = stubTemplatesApi();
    renderPage();

    fireEvent.click(await screen.findByRole('button', { name: 'Import from file or URL' }));
    fireEvent.change(screen.getByLabelText('Or import from a URL'), {
      target: { value: 'https://example.com/pack.zip' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Fetch' }));

    await waitFor(() => {
      const post = fetchMock.mock.calls.find(
        ([url, init]) =>
          String(url).endsWith('/api/templates/inspect') &&
          (init as RequestInit | undefined)?.method === 'POST',
      );
      expect(post).toBeTruthy();
      expect(JSON.parse(String((post![1] as RequestInit).body))).toEqual({
        url: 'https://example.com/pack.zip',
      });
    });
  });
});

describe('TemplatesPage install-time consent (H9)', () => {
  const REACHING = {
    ...INSPECTION,
    credentials: [],
    models: [],
    grants: {
      endpoints: [
        { host: 'api.acme.example', resources: ['custom.acme-send'], user_supplied: false },
        { host: '{param.host}', resources: ['custom.zeta-send'], user_supplied: true },
      ],
      credentials: [{ type: 'api_key', resources: ['custom.acme-send'] }],
      adds: [{ kind: 'Node', name: 'custom.acme-send', version: 1 }],
      settings: [],
    },
  };

  async function openWizard() {
    renderPage();
    fireEvent.click((await screen.findAllByRole('button', { name: 'Install' }))[0]);
  }

  it('shows where the package will send data before it can be installed', async () => {
    stubTemplatesApi({
      inspect: () =>
        new Response(JSON.stringify(REACHING), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
    });
    await openWizard();

    expect(await screen.findByText(/Send data to api\.acme\.example/)).toBeInTheDocument();
    // A host the installer supplies is shown *and* flagged — "somewhere you
    // type in later" is a trust fact, not an unknown to hide.
    expect(screen.getByText(/an address you supply during setup/)).toBeInTheDocument();
    expect(screen.getByText(/Use your api_key credential/)).toBeInTheDocument();
  });

  it('keeps install disabled until the grants are acknowledged, then sends the flag', async () => {
    const fetchMock = stubTemplatesApi({
      inspect: () =>
        new Response(JSON.stringify(REACHING), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
    });
    await openWizard();
    await screen.findByText(/Send data to api\.acme\.example/);

    const install = screen.getByRole('button', { name: 'Install as drafts' });
    expect(install).toBeDisabled();

    fireEvent.click(screen.getByRole('checkbox', { name: /I understand what this package can do/ }));
    expect(install).toBeEnabled();

    fireEvent.click(install);
    await waitFor(() => {
      const call = fetchMock.mock.calls.find(
        ([url, init]) =>
          String(url).endsWith('/api/templates/import') && (init as RequestInit)?.method === 'POST',
      );
      expect(call).toBeDefined();
      expect(JSON.parse(String((call![1] as RequestInit).body))).toMatchObject({
        acknowledged_grants: true,
      });
    });
  });

  it('adds no confirmation step to a package that reaches nothing', async () => {
    stubTemplatesApi({
      inspect: () =>
        new Response(
          JSON.stringify({
            ...INSPECTION,
            credentials: [],
            models: [],
            grants: { endpoints: [], credentials: [], adds: [], settings: [] },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
    });
    await openWizard();

    // Wait for the wizard's own report content, not the catalog card behind
    // it — the card's title is "Support crew" too, and would resolve this
    // `findByText` before the inspect query does.
    await screen.findByText('Flow: Support crew');
    expect(screen.queryByRole('checkbox', { name: /I understand/ })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Install as drafts' })).toBeEnabled();
  });
});

describe('TemplatesPage installed packages', () => {
  it('renders nothing when the workspace has no installs', async () => {
    stubTemplatesApi();
    renderPage();

    await screen.findByText('Support crew'); // wait for the page to settle
    expect(screen.queryByText('Installed packages')).not.toBeInTheDocument();
  });

  it('shows an error line rather than reading a failed fetch as "no installs"', async () => {
    stubTemplatesApi({
      installs: () => new Response('boom', { status: 500 }),
    });
    renderPage();

    expect(await screen.findByText('Installed packages')).toBeTruthy();
    expect(screen.getByText('Couldn’t load your installed packages.')).toBeTruthy();
  });

  it('lists installs with their source badge, importer and resource count', async () => {
    stubTemplatesApi({ installs: () => new Response(JSON.stringify(INSTALLS), { status: 200 }) });
    renderPage();

    expect(await screen.findByText('Installed packages')).toBeTruthy();
    expect(screen.getByText('Gallery')).toBeTruthy();
    expect(screen.getByText('Ada Lovelace')).toBeTruthy();
    expect(screen.getByText('2 resources')).toBeTruthy();
  });

  it('expands a row into its resources, linking live ones and tombstoning deleted ones', async () => {
    stubTemplatesApi({
      installs: () => new Response(JSON.stringify(INSTALLS), { status: 200 }),
      installDetail: () => new Response(JSON.stringify(INSTALL_DETAIL), { status: 200 }),
    });
    renderPage();

    const installedSection = (await screen.findByText('Installed packages')).closest('div')!;
    fireEvent.click(within(installedSection).getByRole('button', { expanded: false }));

    // Scoped to the installed section — the catalog card behind it links to
    // the same "Support crew" text (its own title), and would otherwise
    // resolve this query before the install's own resource list loads.
    const flowLink = await within(installedSection).findByRole('link', { name: 'Support crew' });
    expect(flowLink.getAttribute('href')).toBe('/flows/flow-9/edit');

    const deleted = within(installedSection).getByText('escalation-basics');
    expect(deleted.className).toContain('line-through');
    expect(screen.getByText('deleted')).toBeTruthy();
  });

  it('lands on the new install, pre-expanded, from the wizard’s "View package" action', async () => {
    // the list starts empty; a successful import is what "populates" it, the
    // same way the real API would once the wizard's invalidate() refires it
    let hasInstalled = false;
    stubTemplatesApi({
      installs: () =>
        new Response(JSON.stringify(hasInstalled ? INSTALLS : { items: [] }), { status: 200 }),
      installDetail: () => new Response(JSON.stringify(INSTALL_DETAIL), { status: 200 }),
      import: () => {
        hasInstalled = true;
        return new Response(JSON.stringify(IMPORT_RESULT), { status: 201 });
      },
    });
    renderPage();

    fireEvent.click((await screen.findAllByRole('button', { name: 'Install' }))[0]!);
    await screen.findByText('Flow: Support crew');
    fireEvent.change(screen.getByLabelText(/support_inbox/), {
      target: { value: 'cred-slack' },
    });
    fireEvent.change(screen.getByLabelText(/chat_default/), { target: { value: 'prof-1' } });
    fireEvent.click(screen.getByRole('button', { name: 'Install as drafts' }));
    await screen.findByText('Template installed');

    fireEvent.click(screen.getByRole('button', { name: 'View package' }));

    // the wizard is gone and the install's resources are already expanded
    expect(screen.queryByText('Template installed')).not.toBeInTheDocument();
    const installedSection = (await screen.findByText('Installed packages')).closest('div')!;
    expect(await within(installedSection).findByRole('link', { name: 'Support crew' })).toBeTruthy();
  });
});

/* B3 — the workspace tier. The tab and its count came with A5 and B1; what is
   new here is that an entry in it is installable (its package is in the object
   store, not in `examples/templates/`), that `Manage` reaches exactly its
   publisher and admins, and that an empty tab says where to publish rather
   than offering to clear filters that are not set. */

const WORKSPACE_ENTRY = entry({
  id: 'workspace/front-line-support',
  name: 'front-line-support',
  title: 'Front-line support',
  description: 'Published from this workspace.',
  trust: 'workspace',
  package_url: 'front-line-support',
  published_by: 'user-me',
  template_id: 'tpl-1',
});

const ME = { id: 'user-me', email: 'me@example.com', name: 'Me', workspace_id: 'ws-1', workspace_name: 'Acme', role: 'editor' };

function stubWorkspaceTier({
  items = [entry(), WORKSPACE_ENTRY],
  me = ME,
  unpublish,
}: {
  items?: CatalogEntry[];
  me?: Record<string, unknown>;
  unpublish?: () => Response;
} = {}) {
  const json = (body: unknown, status = 200) =>
    new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input).split('?')[0];
    if (path.endsWith('/api/auth/me')) return Promise.resolve(json(me));
    if (path.endsWith('/api/templates/catalog')) return Promise.resolve(json({ items }));
    if (/\/api\/templates\/workspace\/[^/]+$/.test(path) && init?.method === 'DELETE')
      return Promise.resolve(unpublish ? unpublish() : json({ ...WORKSPACE_ENTRY, id: 'tpl-1' }));
    if (path.endsWith('/api/templates/inspect') && init?.method === 'POST')
      return Promise.resolve(json(INSPECTION));
    return Promise.resolve(json({ items: [] }));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

/** Radix's `TabsTrigger` switches on `mousedown`, not on `click` — a plain
 *  `fireEvent.click` leaves the Official tab selected and the assertions
 *  looking at the wrong grid. */
async function openWorkspaceTab() {
  fireEvent.mouseDown(await screen.findByRole('tab', { name: /Workspace/ }));
}

describe('TemplatesPage workspace tier (B3)', () => {
  it('installs a workspace entry through its published slug, not the gallery', async () => {
    const fetchMock = stubWorkspaceTier();
    renderPage();
    await openWorkspaceTab();

    fireEvent.click(await screen.findByRole('button', { name: 'Install' }));

    await waitFor(() => {
      const call = fetchMock.mock.calls.find(
        ([input, init]) =>
          String(input).endsWith('/api/templates/inspect') &&
          (init as RequestInit | undefined)?.method === 'POST',
      );
      expect(call).toBeTruthy();
      const body = JSON.parse(String((call![1] as RequestInit).body)) as Record<string, unknown>;
      expect(body.workspace).toBe('front-line-support');
      expect(body.gallery).toBeUndefined();
    });
  });

  it('offers Manage to the publisher, and unpublish says installed copies are unaffected', async () => {
    const fetchMock = stubWorkspaceTier();
    renderPage();
    await openWorkspaceTab();

    fireEvent.click(await screen.findByRole('button', { name: 'Manage' }));

    await screen.findByText('Unpublish Front-line support?');
    expect(screen.getByText('Anything already installed from it keeps working.')).toBeTruthy();
    expect(screen.getByText(/An install is a copy, not a link/)).toBeTruthy();
    // v1 is unpublish-only: no bump-version control, not even a disabled one.
    expect(screen.queryByText(/bump version/i)).toBeNull();

    fireEvent.click(screen.getByRole('button', { name: 'Unpublish' }));
    await waitFor(() => {
      const call = fetchMock.mock.calls.find(
        ([, init]) => (init as RequestInit | undefined)?.method === 'DELETE',
      );
      expect(String(call?.[0])).toContain('/api/templates/workspace/tpl-1');
    });
  });

  it('hides Manage from an editor who did not publish it', async () => {
    stubWorkspaceTier({ me: { ...ME, id: 'user-someone-else' } });
    renderPage();
    await openWorkspaceTab();

    await screen.findByText('Front-line support');
    expect(screen.queryByRole('button', { name: 'Manage' })).toBeNull();
  });

  it('offers Manage to an admin who did not publish it', async () => {
    stubWorkspaceTier({ me: { ...ME, id: 'user-someone-else', role: 'admin' } });
    renderPage();
    await openWorkspaceTab();

    expect(await screen.findByRole('button', { name: 'Manage' })).toBeTruthy();
  });

  it('never offers Manage on the bundled tier', async () => {
    stubWorkspaceTier({ me: { ...ME, role: 'owner' } });
    renderPage();

    await screen.findByText('Support crew');
    expect(screen.queryByRole('button', { name: 'Manage' })).toBeNull();
  });

  it('tells an empty workspace tab where to publish instead of offering to clear filters', async () => {
    stubWorkspaceTier({ items: [entry()] });
    renderPage();
    await openWorkspaceTab();

    await screen.findByText('Nothing published from this workspace yet.');
    expect(screen.queryByRole('button', { name: 'Clear filters' })).toBeNull();
  });
});
