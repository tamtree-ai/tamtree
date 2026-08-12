import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { Extension, ExtensionManifest } from '../lib/extensions';
import type { Plugin } from '../lib/plugins';
import { ExtensionsPage } from './ExtensionsPage';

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
