import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { Extension, ExtensionManifest } from '../lib/extensions';
import type { Plugin } from '../lib/plugins';
import type { ComponentState, PluginSet, PluginSetRevision, Rollout } from '../lib/pluginSet';
import { ExtensionsPage } from './ExtensionsPage';

// Radix Tabs switches on mousedown, not click — a bare fireEvent.click never
// dispatches mousedown (precedent: `components/ui/tabs.test.tsx`).
function selectTab(tab: HTMLElement) {
  fireEvent.mouseDown(tab, { button: 0 });
  fireEvent.click(tab);
}

function json(body: unknown, status = 200) {
  return Promise.resolve(
    new Response(JSON.stringify(body), {
      status,
      headers: { 'Content-Type': 'application/json' },
    }),
  );
}

const plugin = (overrides: Partial<Plugin> = {}): Plugin => ({
  name: 'tamtree-nodes-community',
  version: '1.2.0',
  kinds: ['action'],
  enabled: true,
  node_count: 4,
  updated_at: '2026-07-07T10:00:00',
  ...overrides,
});

function manifest(overrides: Partial<ExtensionManifest> = {}): ExtensionManifest {
  return {
    name: 'acmevector',
    display_name: 'AcmeVector',
    description: "Acme's hosted vector store.",
    icon: null,
    version: 1,
    tier: 'code',
    group_label: 'Bring your own',
    badges: [],
    params: [],
    credentials: [],
    supports_probe: false,
    docs_url: null,
    ...overrides,
  };
}

function extension(overrides: Partial<Extension> = {}): Extension {
  return {
    name: 'acmevector',
    family: 'vector_stores',
    tier: 'code',
    manifest: manifest(),
    declared: true,
    capabilities: { native_hybrid: true, native_keyword: false },
    plugin: 'tamtree-acme',
    enabled: true,
    ...overrides,
  };
}

function stubApi(plugins: Plugin[], extensions: Extension[]) {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (init?.method === 'PATCH') {
      const name = decodeURIComponent(url.split('/').pop() ?? '');
      const body = JSON.parse(String(init.body)) as { enabled: boolean };
      const found = plugins.find((entry) => entry.name === name) ?? plugin();
      return Promise.resolve(
        new Response(JSON.stringify({ ...found, enabled: body.enabled }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    if (url.includes('/api/plugins')) {
      return Promise.resolve(
        new Response(JSON.stringify({ items: plugins }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    if (url.includes('/api/extensions')) {
      return Promise.resolve(
        new Response(JSON.stringify({ items: extensions }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    return Promise.resolve(new Response('not found', { status: 404 }));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

afterEach(() => vi.unstubAllGlobals());

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/extensions']}>
        <ExtensionsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('ExtensionsPage', () => {
  it('lists discovered node plugins with version, kinds, and step count', async () => {
    stubApi([plugin({ kinds: ['action', 'trigger'] })], []);
    mount();
    expect(await screen.findByText('tamtree-nodes-community')).toBeInTheDocument();
    expect(screen.getByText('v1.2.0')).toBeInTheDocument();
    expect(screen.getByText('action, trigger')).toBeInTheDocument();
    expect(screen.getByText('4')).toBeInTheDocument();
  });

  it('shows the nodes empty state when none are installed', async () => {
    stubApi([], []);
    mount();
    expect(await screen.findByText('No plugins installed.')).toBeInTheDocument();
  });

  it('toggles a plugin off via the switch', async () => {
    const fetchMock = stubApi([plugin({ enabled: true })], []);
    mount();
    const toggle = await screen.findByRole('switch', {
      name: 'Disable tamtree-nodes-community',
    });
    fireEvent.click(toggle);
    await waitFor(() => {
      const patched = fetchMock.mock.calls.find(([, init]) => init?.method === 'PATCH');
      expect(patched).toBeDefined();
      expect(String(patched?.[0])).toContain('/api/plugins/tamtree-nodes-community');
      expect(JSON.parse(String(patched?.[1]?.body))).toEqual({ enabled: false });
    });
  });

  it('groups other-family extensions into sections with tier badges and family detail', async () => {
    stubApi(
      [],
      [
        extension(),
        extension({
          name: 'acme-tickets',
          family: 'knowledge_sources',
          tier: 'declarative',
          manifest: manifest({
            name: 'acme-tickets',
            display_name: 'Acme Tickets',
            description: 'Tickets from the Acme API.',
            tier: 'declarative',
          }),
          capabilities: null,
          plugin: null,
        }),
        extension({
          name: 'slack-notify',
          family: 'tools',
          tier: 'code',
          manifest: manifest({
            name: 'slack-notify',
            display_name: 'Slack notify',
            description: 'Posts a message to a Slack channel.',
            tier: 'code',
          }),
          capabilities: null,
          plugin: 'tamtree-slack',
        }),
      ],
    );
    mount();

    // A capability list, when the server populates one, is the detail column.
    expect(await screen.findByText('Vector stores')).toBeInTheDocument();
    expect(screen.getByText('AcmeVector')).toBeInTheDocument();
    expect(screen.getAllByText('Code')).toHaveLength(2); // acmevector + slack-notify
    expect(screen.getByText('native hybrid')).toBeInTheDocument();

    // No capabilities on this code extension: the distribution name is "all
    // an operator can act on" (the spec's own words) and fills the detail
    // column instead.
    expect(screen.getByText('Tools')).toBeInTheDocument();
    expect(screen.getByText('Slack notify')).toBeInTheDocument();
    expect(screen.getByText('tamtree-slack')).toBeInTheDocument();

    // Declarative, with neither capabilities nor a distribution — an em dash.
    expect(screen.getByText('Knowledge sources')).toBeInTheDocument();
    expect(screen.getByText('Acme Tickets')).toBeInTheDocument();
    expect(screen.getByText('Declarative')).toBeInTheDocument();
    expect(screen.getAllByText('—')).toHaveLength(1);

    // A family with nothing in the response gets no section at all.
    expect(screen.queryByText('Guardrails')).not.toBeInTheDocument();
  });

  it('excludes code nodes from family grouping but gives declarative nodes their own section', async () => {
    stubApi(
      [],
      [
        extension({
          name: 'community-action',
          family: 'nodes',
          tier: 'code',
          manifest: manifest({
            name: 'community-action',
            display_name: 'Community action',
            tier: 'code',
          }),
          capabilities: null,
          plugin: 'tamtree-nodes-community',
        }),
        extension({
          name: 'approval-gate',
          family: 'nodes',
          tier: 'declarative',
          manifest: manifest({
            name: 'approval-gate',
            display_name: 'Approval gate',
            tier: 'declarative',
          }),
          capabilities: null,
          plugin: null,
        }),
      ],
    );
    mount();

    // The declarative node has no `workspace_plugins` record, so it needs a
    // home outside the plugin table — its own, differently-labelled section.
    expect(await screen.findByText('Nodes (declarative)')).toBeInTheDocument();
    expect(screen.getByText('Approval gate')).toBeInTheDocument();

    // The code node is not duplicated into a family section — the (empty)
    // plugin table above is its only home.
    expect(screen.queryByText('Community action')).not.toBeInTheDocument();
    expect(screen.getByText('No plugins installed.')).toBeInTheDocument();
  });

  it('shows an em dash instead of a fabricated version for an undeclared extension', async () => {
    stubApi([], [extension({ declared: false, capabilities: null, plugin: 'tamtree-legacy' })]);
    mount();

    // The whole manifest is synthesized when nothing was declared — showing
    // "v1" next to it would read as a real, author-set number.
    expect(await screen.findByText('AcmeVector')).toBeInTheDocument();
    expect(screen.getByText('—')).toBeInTheDocument();
  });

  it('shows "dense only" rather than a distribution name for a vector store with no native capabilities', async () => {
    stubApi([], [extension({ capabilities: { native_hybrid: false, native_keyword: false } })]);
    mount();
    expect(await screen.findByText('dense only')).toBeInTheDocument();
  });

  it("invalidates the extensions query after a plugin toggle, since one distribution's rows can span families", async () => {
    const fetchMock = stubApi([plugin({ enabled: true })], [extension()]);
    mount();
    await screen.findByText('AcmeVector');
    const before = fetchMock.mock.calls.filter(([u]) => String(u).includes('/api/extensions')).length;

    const toggle = await screen.findByRole('switch', { name: 'Disable tamtree-nodes-community' });
    fireEvent.click(toggle);

    await waitFor(() => {
      const after = fetchMock.mock.calls.filter(([u]) => String(u).includes('/api/extensions')).length;
      expect(after).toBeGreaterThan(before);
    });
  });

  it('shows an error line when the extensions fetch fails without blanking the nodes section', async () => {
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes('/api/plugins')) {
        return Promise.resolve(
          new Response(JSON.stringify({ items: [plugin()] }), {
            status: 200,
            headers: { 'Content-Type': 'application/json' },
          }),
        );
      }
      return Promise.resolve(new Response('boom', { status: 500 }));
    });
    vi.stubGlobal('fetch', fetchMock);
    mount();

    expect(await screen.findByText('tamtree-nodes-community')).toBeInTheDocument();
    expect(
      await screen.findByText("Couldn't load your extensions — refresh to try again."),
    ).toBeInTheDocument();
  });
});

/* ------------------------------------------------------- B4: Declared tab */

const CONFLUENCE = 'acme-tamtree-confluence==1.2.0';
const EMPTY_HASH = 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855';
const SET_HASH = '1a2b3c4d5e6f7788990011223344556677889900aabbccddeeff001122334455';

function revision(overrides: Partial<PluginSetRevision> = {}): PluginSetRevision {
  return {
    revision: 7,
    requirements: [CONFLUENCE],
    set_hash: SET_HASH,
    note: 'Adds the Confluence knowledge source.',
    created_by: 'user:11111111-1111-1111-1111-111111111111',
    created_at: '2026-08-12T09:00:00Z',
    ...overrides,
  };
}

function componentState(overrides: Partial<ComponentState> = {}): ComponentState {
  return {
    component: 'api',
    booted_at: '2026-08-12T09:05:00Z',
    set_hash: SET_HASH,
    requirements: [CONFLUENCE],
    converged: true,
    ...overrides,
  };
}

interface DeclaredStub {
  pluginSet?: PluginSet;
  /** An `{ error: { code, message } }` envelope at this status instead of a body. */
  refusal?: { status: number; code: string; message: string };
  rollout?: Rollout;
  role?: string;
  posted?: PluginSetRevision;
}

function stubDeclared(stub: DeclaredStub = {}) {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.includes('/api/auth/me')) {
      return json({
        id: 'u1',
        email: 'owner@example.com',
        name: 'Owner',
        workspace_id: 'w1',
        workspace_name: 'Acme',
        role: stub.role ?? 'owner',
      });
    }
    if (url.includes('/api/plugins')) return json({ items: [] });
    if (url.includes('/api/extensions')) return json({ items: [] });
    if (url.includes('/api/admin/plugin-set/rollout')) {
      return json(
        stub.rollout ?? {
          desired: null,
          desired_set_hash: EMPTY_HASH,
          components: [],
          converged: false,
        },
      );
    }
    if (url.includes('/api/admin/plugin-set')) {
      if (init?.method === 'POST') {
        return json(stub.posted ?? revision({ revision: 8, note: '' }));
      }
      if (stub.refusal) {
        const { status, ...error } = stub.refusal;
        return json({ error }, status);
      }
      return json(stub.pluginSet ?? { current: null, set_hash: EMPTY_HASH, history: [] });
    }
    return Promise.resolve(new Response('not found', { status: 404 }));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

async function openDeclared() {
  selectTab(await screen.findByRole('tab', { name: /Declared/ }));
}

describe('ExtensionsPage — Declared tab', () => {
  it('renders the current revision, its history and the rollout', async () => {
    stubDeclared({
      pluginSet: {
        current: revision(),
        set_hash: SET_HASH,
        history: [
          revision({
            revision: 6,
            requirements: [],
            set_hash: EMPTY_HASH,
            note: 'Back to a stock image.',
          }),
        ],
      },
      rollout: {
        desired: revision(),
        desired_set_hash: SET_HASH,
        components: [
          componentState(),
          componentState({ component: 'worker', set_hash: EMPTY_HASH, converged: false }),
        ],
        converged: false,
      },
    });
    mount();
    await openDeclared();

    // Two tabs, and only two — Develop is B5, not this task.
    expect(screen.getAllByRole('tab')).toHaveLength(2);

    // The current revision: its pinned lines, note and provenance. Scoped to
    // the list, because the append form below is prefilled with the same line.
    const pinned = (await screen.findAllByText(CONFLUENCE)).filter((el) => el.tagName === 'LI');
    expect(pinned).toHaveLength(1);
    expect(screen.getByText('Adds the Confluence knowledge source.')).toBeInTheDocument();
    expect(screen.getAllByText(/Revision 7/).length).toBeGreaterThan(0);
    expect(
      screen.getAllByText('user:11111111-1111-1111-1111-111111111111').length,
    ).toBeGreaterThan(0);

    // The rollout: per-component convergence, and the instance-wide answer.
    expect(screen.getByText('api')).toBeInTheDocument();
    expect(screen.getByText('worker')).toBeInTheDocument();
    expect(screen.getByText('Declared set')).toBeInTheDocument();
    expect(screen.getByText('An older set')).toBeInTheDocument();
    expect(screen.getByText('Not converged')).toBeInTheDocument();
    expect(screen.queryByText('Every component converged')).not.toBeInTheDocument();

    // History, excluding the current revision.
    expect(screen.getByText('History')).toBeInTheDocument();
    expect(screen.getByText('Back to a stock image.')).toBeInTheDocument();
    expect(screen.getByText(/Revision 6/)).toBeInTheDocument();
  });

  it('states plainly that a revision changes nothing until an image is built from it', async () => {
    stubDeclared({ pluginSet: { current: revision(), set_hash: SET_HASH, history: [] } });
    mount();
    await openDeclared();

    // The one thing this task exists to get right (D-H8 / SEC-G1): the exact
    // sentence, on the form, not in a tooltip. A UI that implies
    // "saved = installed" misrepresents the property that makes exposing this
    // API safe at all — and every other assertion in this file passes either way.
    expect(
      await screen.findByText(
        'Writing a revision changes nothing until an operator builds an image from it.',
      ),
    ).toBeInTheDocument();
    expect(screen.getByText('Declaring is not installing')).toBeInTheDocument();
    expect(screen.getByText('tamtree plugins export-requirements')).toBeInTheDocument();
    expect(screen.queryByText(/plugins are installed/i)).not.toBeInTheDocument();

    // …and the form it belongs to is really there.
    expect(screen.getByLabelText('Pinned requirements')).toBeInTheDocument();
    expect(screen.getByLabelText('Note')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Record revision' })).toBeEnabled();
  });

  it('hides the Declared tab entirely when the hosted profile refuses the surface', async () => {
    const fetchMock = stubDeclared({
      refusal: {
        status: 403,
        code: 'not_available',
        message:
          'The plugin set is a self-host operator surface. On the hosted multi-tenant profile, '
          + 'code plugins are Tamtree’s own image contents (SEC-G1).',
      },
    });
    mount();

    await screen.findByText('No plugins installed.');
    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith('/api/admin/plugin-set', expect.anything()),
    );
    // Let react-query settle the rejection before asserting on an absence —
    // otherwise this would pass on the still-pending state too, which is the
    // one thing that would make the assertion meaningless.
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 0));
    });

    expect(screen.queryByRole('tab', { name: /Declared/ })).not.toBeInTheDocument();
    expect(screen.getAllByRole('tab')).toHaveLength(1);
    // Hidden, not rendered-then-errored: the refusal text never reaches the page.
    expect(screen.queryByText(/self-host operator surface/)).not.toBeInTheDocument();
    // And nothing else on the surface is called once it is known to be refused.
    expect(fetchMock.mock.calls.some(([url]) => String(url).includes('/rollout'))).toBe(false);
  });

  it('keeps the tab for a role refusal, which is a fact about the caller, not the instance', async () => {
    stubDeclared({
      role: 'member',
      refusal: {
        status: 403,
        code: 'forbidden',
        message: 'This action requires the admin role',
      },
    });
    mount();
    await openDeclared();

    expect(
      await screen.findByText(
        'Only an admin or owner can see the declared plugin set for this instance.',
      ),
    ).toBeInTheDocument();
  });

  it('reports an instance with no boot reports as not converged, rather than converged', async () => {
    stubDeclared({
      pluginSet: { current: revision(), set_hash: SET_HASH, history: [] },
      rollout: {
        desired: revision(),
        desired_set_hash: SET_HASH,
        components: [],
        converged: false,
      },
    });
    mount();
    await openDeclared();

    // The server sets `converged: false` here deliberately — nothing has
    // confirmed anything. Showing an empty table under a green heading would
    // turn that into "no evidence of divergence".
    expect(
      await screen.findByText('No component has reported its plugin set.'),
    ).toBeInTheDocument();
    expect(screen.getByText('Not converged')).toBeInTheDocument();
    expect(screen.queryByText('Every component converged')).not.toBeInTheDocument();
  });

  it('posts the whole declared set and says the revision is recorded, not installed', async () => {
    const fetchMock = stubDeclared({
      pluginSet: { current: revision(), set_hash: SET_HASH, history: [] },
      posted: revision({ revision: 8, requirements: [CONFLUENCE, 'acme-tamtree-jira==0.4.1'] }),
    });
    mount();
    await openDeclared();

    // A revision replaces the whole set, so the box starts from the current
    // lines — an operator typing only the new one would silently un-declare
    // everything else.
    const requirements = await screen.findByLabelText('Pinned requirements');
    expect(requirements).toHaveValue(CONFLUENCE);

    fireEvent.change(requirements, {
      target: { value: `${CONFLUENCE}\n  acme-tamtree-jira==0.4.1  \n\n` },
    });
    fireEvent.change(screen.getByLabelText('Note'), { target: { value: 'Adds Jira.' } });
    fireEvent.click(screen.getByRole('button', { name: 'Record revision' }));

    await waitFor(() => {
      const posted = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST');
      expect(posted).toBeDefined();
      expect(String(posted?.[0])).toBe('/api/admin/plugin-set');
      expect(JSON.parse(String(posted?.[1]?.body))).toEqual({
        requirements: [CONFLUENCE, 'acme-tamtree-jira==0.4.1'],
        note: 'Adds Jira.',
      });
    });

    // The success copy is as load-bearing as the form's: "recorded" is the
    // whole claim, and it must not read as "installed".
    expect(
      await screen.findByText('Revision 8 recorded — nothing is installed yet'),
    ).toBeInTheDocument();
  });

  it('disables the form for an admin, since appending a revision is owner-only', async () => {
    stubDeclared({
      role: 'admin',
      pluginSet: { current: revision(), set_hash: SET_HASH, history: [] },
    });
    mount();
    await openDeclared();

    expect(await screen.findByRole('button', { name: 'Record revision' })).toBeDisabled();
    expect(screen.getByLabelText('Pinned requirements')).toBeDisabled();
    expect(
      screen.getByText(
        'Only a workspace owner can declare a revision. You can read the set and its rollout here.',
      ),
    ).toBeInTheDocument();
  });
});
