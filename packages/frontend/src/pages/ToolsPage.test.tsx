import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { useState, type ReactNode } from 'react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ToastProvider } from '../components/ui/toast';
import { PageHeaderContext } from '../layouts/AppShell';
import type { McpServerRollup, McpServerRollupItem } from '../lib/mcp-rollup';
import type { McpServer, Tool } from '../lib/tools';
import { ToolsPage } from './ToolsPage';

// ToolsPage hands its title + "Connect MCP server" action to the shell
// header via `usePageHeader` (AgentsPage.test.tsx precedent) — a bare mount
// renders neither without this harness.
function HeaderHarness({ children }: { children: ReactNode }) {
  const [header, setHeader] = useState<{ title: string; action?: ReactNode } | null>(null);
  return (
    <PageHeaderContext.Provider value={setHeader}>
      <header>
        {header && <h1>{header.title}</h1>}
        {header?.action}
      </header>
      {children}
    </PageHeaderContext.Provider>
  );
}

// Radix Tabs switches on mousedown, not click.
function selectTab(name: RegExp) {
  const tab = screen.getByRole('tab', { name });
  fireEvent.mouseDown(tab, { button: 0 });
  fireEvent.click(tab);
}

// Radix DropdownMenu (FilterChip's dropdown shape, and the card's row-action
// Menu) opens on pointerdown, not click.
function openMenu(trigger: HTMLElement) {
  fireEvent.pointerDown(trigger, { button: 0, pointerType: 'mouse' });
}

// CountChip renders its count in a nested <span>, so the label text is split
// across sibling nodes — match on the element's full normalized textContent.
function chipText(target: string) {
  return (_content: string, element: Element | null) =>
    element?.tagName === 'SPAN' &&
    element?.textContent?.replace(/\s+/g, ' ').trim() === target;
}

const server = (overrides: Partial<McpServer> = {}): McpServer => ({
  id: '01980000-0000-7000-8000-000000000009',
  name: 'CRM tools',
  url: 'https://mcp.example.com/mcp',
  status: 'healthy',
  description: '',
  last_sync_at: '2026-07-31T10:00:00Z',
  last_error: null,
  tool_count: 3,
  auth_type: 'none',
  credential_id: null,
  auth_status: 'public',
  created_at: '2026-07-07T10:00:00',
  updated_at: '2026-07-07T10:00:00',
  ...overrides,
});

const rollupItem = (overrides: Partial<McpServerRollupItem> = {}): McpServerRollupItem => ({
  server_id: '01980000-0000-7000-8000-000000000009',
  tool_count: 3,
  needs_review_count: 0,
  side_effecting_count: 0,
  agents_using: 0,
  calls: 0,
  calls_by_day: [0, 0, 0, 0, 0, 0, 0],
  last_call_at: null,
  ...overrides,
});

function rollup(items: McpServerRollupItem[]): McpServerRollup {
  return {
    window_days: 7,
    totals: {
      servers_total: items.length,
      servers_healthy: items.length,
      servers_attention: 0,
      tools_total: items.reduce((sum, i) => sum + i.tool_count, 0),
      needs_review_total: items.reduce((sum, i) => sum + i.needs_review_count, 0),
      calls: items.reduce((sum, i) => sum + i.calls, 0),
    },
    items,
  };
}

const tool = (overrides: Partial<Tool> = {}): Tool => ({
  id: '01980000-0000-7000-8000-000000000001',
  name: 'search_issues',
  description: 'Search issues in the tracker',
  kind: 'mcp_external',
  side_effecting: false,
  review_status: 'approved',
  mcp_server_id: null,
  mcp_server_name: null,
  endpoint: null,
  entrypoint: null,
  flow_id: null,
  input_schema: {},
  egress_allowlist: [],
  spec: { id: '01980000-0000-7000-8000-000000000001', kind: 'mcp_external', side_effecting: false },
  annotations: {},
  ...overrides,
});

function stubApi({
  servers = [],
  rollupData,
  tools = [],
  role = 'admin',
}: {
  servers?: McpServer[];
  rollupData?: McpServerRollup;
  tools?: Tool[];
  role?: string;
}) {
  const json = (body: unknown, status = 200) =>
    Promise.resolve(
      new Response(body === null ? null : JSON.stringify(body), {
        status,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.startsWith('/api/auth/me')) {
      return json({ id: 'u1', email: 'a@b.c', name: 'A', workspace_id: 'w', workspace_name: 'W', role });
    }
    if (url.includes('/api/mcp-servers/rollup')) {
      return json(rollupData ?? rollup(servers.map((s) => rollupItem({ server_id: s.id, tool_count: s.tool_count }))));
    }
    if (url.match(/\/api\/mcp-servers\/[^/]+\/sync$/) && init?.method === 'POST') {
      return json({ created: 0, updated: 1, pending_review: 0, total: 1 });
    }
    if (url.match(/\/api\/mcp-servers\/[^/]+\/approve$/) && init?.method === 'POST') {
      return json({ created: 0, updated: 0, pending_review: 0, total: 0 });
    }
    if (init?.method === 'DELETE') return json(null, 204);
    if (url.endsWith('/api/mcp-servers') && init?.method === 'POST') {
      return json(server({ id: 'new', name: 'New server' }), 201);
    }
    if (url.endsWith('/api/mcp-servers')) return json({ items: servers });
    if (url.includes('/api/tools')) return json({ items: tools });
    return json({ items: [] });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <MemoryRouter initialEntries={['/tools']}>
          <HeaderHarness>
            <ToolsPage />
          </HeaderHarness>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('ToolsPage', () => {
  it('lists MCP servers as cards with their key facts', async () => {
    stubApi({
      servers: [
        server({}),
        server({ id: 's2', name: 'Weather API', tool_count: 5, auth_type: 'oauth2' }),
      ],
    });
    mount();
    expect(await screen.findByText('CRM tools')).toBeTruthy();
    expect(screen.getByText('Weather API')).toBeTruthy();
    expect(screen.getByText('OAuth')).toBeTruthy();
    // CountChip splits the count and label across sibling nodes.
    expect(screen.getByText(chipText('3 tools'))).toBeTruthy();
    expect(screen.getByText(chipText('5 tools'))).toBeTruthy();
  });

  it('shows the onboarding empty state with a connect action, and keeps All tools reachable', async () => {
    stubApi({ servers: [], tools: [tool({ name: 'built_in_search', mcp_server_id: null })] });
    mount();
    expect(await screen.findByText('No MCP servers yet.')).toBeTruthy();

    selectTab(/All tools/);
    expect(await screen.findByText('built_in_search')).toBeTruthy();
  });

  it('opens the connect drawer from the header action', async () => {
    stubApi({ servers: [] });
    mount();
    await screen.findByText('No MCP servers yet.');
    fireEvent.click(screen.getByRole('button', { name: 'Connect MCP server' }));
    expect(await screen.findByText('Connect an MCP server')).toBeTruthy();
  });

  it('transitions from the onboarding empty state to a populated grid after a first connect, without a reload', async () => {
    // Mutable so the mock server "creates" a real row the next GET picks up —
    // this is what proves the transition is driven by query invalidation, not
    // a hardcoded fixture.
    let servers: McpServer[] = [];
    const json = (body: unknown, status = 200) =>
      Promise.resolve(
        new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } }),
      );
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.startsWith('/api/auth/me')) {
        return json({ id: 'u1', email: 'a@b.c', name: 'A', workspace_id: 'w', workspace_name: 'W', role: 'admin' });
      }
      if (url.includes('/api/mcp-servers/rollup')) {
        return json(rollup(servers.map((s) => rollupItem({ server_id: s.id, tool_count: s.tool_count }))));
      }
      if (url.endsWith('/api/mcp-servers') && init?.method === 'POST') {
        servers = [server({ id: 'new', name: 'New server', tool_count: 0 })];
        return json(servers[0], 201);
      }
      if (url.match(/\/api\/mcp-servers\/[^/]+\/sync$/) && init?.method === 'POST') {
        servers = [{ ...servers[0], tool_count: 2 }];
        return json({ created: 2, updated: 0, pending_review: 0, total: 2 });
      }
      if (url.endsWith('/api/mcp-servers')) return json({ items: servers });
      if (url.includes('/api/tools')) return json({ items: [] });
      return json({ items: [] });
    });
    vi.stubGlobal('fetch', fetchMock);

    mount();
    await screen.findByText('No MCP servers yet.');

    fireEvent.click(screen.getByRole('button', { name: 'Connect MCP server' }));
    await screen.findByText('Connect an MCP server');
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'New server' } });
    fireEvent.change(screen.getByLabelText('Server URL'), {
      target: { value: 'https://mcp.example.com/mcp' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Connect & sync' }));

    fireEvent.click(await screen.findByRole('button', { name: 'Done' }));

    expect(screen.queryByText('No MCP servers yet.')).toBeNull();
    expect(await screen.findByText('New server')).toBeTruthy();
  });

  it('shows skeleton cards while the server list is still loading, never a zeroed strip', async () => {
    let resolveServers!: (response: Response) => void;
    const pending = new Promise<Response>((resolve) => {
      resolveServers = resolve;
    });
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.startsWith('/api/auth/me')) return Promise.resolve(new Response(null, { status: 401 }));
      if (url.includes('/api/mcp-servers/rollup')) {
        return Promise.resolve(
          new Response(JSON.stringify(rollup([])), { status: 200, headers: { 'Content-Type': 'application/json' } }),
        );
      }
      if (url.includes('/api/tools')) {
        return Promise.resolve(
          new Response(JSON.stringify({ items: [] }), { status: 200, headers: { 'Content-Type': 'application/json' } }),
        );
      }
      return pending;
    });
    vi.stubGlobal('fetch', fetchMock);

    const { container } = mount();
    expect(container.querySelectorAll('.skeleton').length).toBeGreaterThan(0);
    expect(screen.queryByText('CRM tools')).toBeNull();
    expect(screen.queryByText('0')).toBeNull();

    resolveServers(
      new Response(JSON.stringify({ items: [server({})] }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
    expect(await screen.findByText('CRM tools')).toBeTruthy();
  });

  it('degrades the stat strip to — when the rollup fetch fails, without blanking the list', async () => {
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.startsWith('/api/auth/me')) return Promise.resolve(new Response(null, { status: 401 }));
      if (url.includes('/api/mcp-servers/rollup')) return Promise.resolve(new Response(null, { status: 500 }));
      if (url.endsWith('/api/mcp-servers')) {
        return Promise.resolve(
          new Response(JSON.stringify({ items: [server({})] }), {
            status: 200,
            headers: { 'Content-Type': 'application/json' },
          }),
        );
      }
      return Promise.resolve(
        new Response(JSON.stringify({ items: [] }), { status: 200, headers: { 'Content-Type': 'application/json' } }),
      );
    });
    vi.stubGlobal('fetch', fetchMock);
    mount();

    expect(await screen.findByText('CRM tools')).toBeTruthy();
    expect(screen.getAllByText('—').length).toBeGreaterThan(0);
  });

  // R2-F-012/R3-F-008: the description slot is omitted entirely for a server
  // with none, rather than filled with "No description yet" filler.
  it('omits the description slot for a server with an empty description', async () => {
    stubApi({ servers: [server({ description: '' })] });
    mount();
    expect(await screen.findByText('CRM tools')).toBeTruthy();
    expect(screen.queryByText('No description yet')).toBeNull();
  });

  it('searches servers by name', async () => {
    stubApi({ servers: [server({ name: 'CRM tools' }), server({ id: 's2', name: 'Weather API' })] });
    mount();
    await screen.findByText('CRM tools');
    fireEvent.change(screen.getByLabelText('Search servers'), { target: { value: 'weather' } });
    expect(screen.queryByText('CRM tools')).toBeNull();
    expect(screen.getByText('Weather API')).toBeTruthy();
  });

  it('filters by the Needs review tab and shows the attention queue', async () => {
    stubApi({
      servers: [server({ id: 's1', name: 'Healthy server' }), server({ id: 's2', name: 'Drifted server', status: 'pending_review' })],
      rollupData: rollup([
        rollupItem({ server_id: 's1' }),
        rollupItem({ server_id: 's2', needs_review_count: 2 }),
      ]),
    });
    mount();
    expect(await screen.findByText('Needs your attention')).toBeTruthy();
    expect(screen.getByText('2 tools have changed')).toBeTruthy();

    selectTab(/Needs review/);
    // "Drifted server" now appears twice: once in the still-visible attention
    // queue, once as the filtered result card.
    expect(screen.getAllByText('Drifted server').length).toBeGreaterThan(0);
    expect(screen.queryByText('Healthy server')).toBeNull();
  });

  it('has no attention queue when nothing needs attention', async () => {
    stubApi({ servers: [server({})] });
    mount();
    await screen.findByText('CRM tools');
    expect(screen.queryByText('Needs your attention')).toBeNull();
  });

  it('shows the All tools tab with Read-only and "Asks a person" risk indicators', async () => {
    stubApi({
      servers: [server({})],
      tools: [
        tool({ id: 't1', name: 'search_crm', side_effecting: false }),
        tool({ id: 't2', name: 'issue_refund', side_effecting: true }),
      ],
    });
    mount();
    await screen.findByText('CRM tools');
    selectTab(/All tools/);

    expect(await screen.findByText('search_crm')).toBeTruthy();
    expect(screen.getByText('issue_refund')).toBeTruthy();
    const table = screen.getByRole('table');
    expect(within(table).getByText('Read-only')).toBeTruthy();
    expect(within(table).getByText('Asks a person first')).toBeTruthy();
    // The banned word never labels a tool row.
    expect(screen.queryByText(/needs approval/i)).toBeNull();
  });

  it('opens the tool inspector drawer from the All tools table', async () => {
    stubApi({
      servers: [],
      tools: [tool({ id: 't1', name: 'search_crm' })],
    });
    mount();
    await screen.findByText('No MCP servers yet.');
    selectTab(/All tools/);
    fireEvent.click(await screen.findByText('search_crm'));
    expect(await screen.findByText('Test this tool')).toBeTruthy();
  });

  it('toggles between cards and table views, listing the same servers', async () => {
    stubApi({ servers: [server({ name: 'CRM tools' })] });
    mount();
    await screen.findByText('CRM tools');

    fireEvent.click(screen.getByRole('radio', { name: 'Table' }));
    expect(screen.getByRole('table')).toBeTruthy();
    expect(within(screen.getByRole('table')).getByText('CRM tools')).toBeTruthy();

    fireEvent.click(screen.getByRole('radio', { name: 'Cards' }));
    expect(screen.queryByRole('table')).toBeNull();
    expect(screen.getByText('CRM tools')).toBeTruthy();
  });

  it('pins a server from the card menu and keeps it pinned across a remount', async () => {
    stubApi({
      servers: [server({ id: 's1', name: 'Alpha' }), server({ id: 's2', name: 'Zeta' })],
    });
    const { unmount } = mount();
    await screen.findByText('Alpha');

    openMenu(screen.getByRole('button', { name: 'Actions for Zeta' }));
    fireEvent.click(await screen.findByText('Pin'));
    expect(await screen.findByLabelText('Unpin Zeta')).toBeTruthy();

    unmount();
    stubApi({
      servers: [server({ id: 's1', name: 'Alpha' }), server({ id: 's2', name: 'Zeta' })],
    });
    mount();
    expect(await screen.findByLabelText('Unpin Zeta')).toBeTruthy();
  });

  it('disconnects a server only after confirming', async () => {
    const fetchMock = stubApi({ servers: [server({ name: 'CRM tools' })] });
    mount();
    await screen.findByText('CRM tools');

    openMenu(screen.getByRole('button', { name: 'Actions for CRM tools' }));
    fireEvent.click(await screen.findByText('Disconnect'));
    expect(await screen.findByText('Disconnect “CRM tools”?')).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: 'Disconnect' }));
    await vi.waitFor(() => {
      const call = fetchMock.mock.calls.find(([, init]) => (init as RequestInit)?.method === 'DELETE');
      expect(call).toBeTruthy();
    });
  });

  it('shows a distinct empty-filter state with a working Clear filters', async () => {
    stubApi({ servers: [server({ name: 'CRM tools' })] });
    mount();
    await screen.findByText('CRM tools');
    fireEvent.change(screen.getByLabelText('Search servers'), { target: { value: 'nothing matches this' } });
    expect(await screen.findByText('No servers match these filters.')).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: 'Clear filters' }));
    expect(await screen.findByText('CRM tools')).toBeTruthy();
  });
});
