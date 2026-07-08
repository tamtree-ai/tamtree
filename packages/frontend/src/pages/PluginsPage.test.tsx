import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { Plugin } from '../lib/plugins';
import { PluginsPage } from './PluginsPage';

const plugin = (overrides: Partial<Plugin>): Plugin => ({
  name: 'tamtree-nodes-community',
  version: '1.2.0',
  kinds: ['action'],
  enabled: true,
  node_count: 4,
  updated_at: '2026-07-07T10:00:00',
  ...overrides,
});

function stubApi(items: Plugin[]) {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (init?.method === 'PATCH') {
      const name = decodeURIComponent(url.split('/').pop() ?? '');
      const body = JSON.parse(String(init.body)) as { enabled: boolean };
      const found = items.find((entry) => entry.name === name) ?? plugin({});
      return Promise.resolve(
        new Response(JSON.stringify({ ...found, enabled: body.enabled }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    return Promise.resolve(
      new Response(JSON.stringify({ items }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/plugins']}>
        <PluginsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('PluginsPage', () => {
  it('lists discovered plugins with version, kinds, and step count', async () => {
    stubApi([plugin({ name: 'tamtree-nodes-community', kinds: ['action', 'trigger'] })]);
    mount();
    expect(await screen.findByText('tamtree-nodes-community')).toBeInTheDocument();
    expect(screen.getByText('1.2.0')).toBeInTheDocument();
    expect(screen.getByText('action, trigger')).toBeInTheDocument();
    expect(screen.getByText('4')).toBeInTheDocument();
  });

  it('shows an empty state when no plugins are installed', async () => {
    stubApi([]);
    mount();
    expect(await screen.findByText('No plugins installed.')).toBeInTheDocument();
  });

  it('toggles a plugin off via the switch', async () => {
    const fetchMock = stubApi([plugin({ name: 'tamtree-nodes-community', enabled: true })]);
    mount();
    const toggle = await screen.findByRole('switch', {
      name: 'Disable tamtree-nodes-community',
    });
    fireEvent.click(toggle);
    await vi.waitFor(() => {
      const patched = fetchMock.mock.calls.find(([, init]) => init?.method === 'PATCH');
      expect(patched).toBeDefined();
      expect(String(patched?.[0])).toContain('/api/plugins/tamtree-nodes-community');
      expect(JSON.parse(String(patched?.[1]?.body))).toEqual({ enabled: false });
    });
  });
});
