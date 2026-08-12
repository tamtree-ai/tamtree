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
