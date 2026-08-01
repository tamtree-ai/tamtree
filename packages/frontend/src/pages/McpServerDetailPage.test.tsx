import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { useRef, useState, type ReactNode } from 'react';
import { Link, MemoryRouter, Route, Routes } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ToastProvider } from '../components/ui/toast';
import { LeaveGuardContext, PageHeaderContext } from '../layouts/AppShell';
import type { McpServerRollup, McpServerRollupItem } from '../lib/mcp-rollup';
import type { McpServer, McpServerUsageAgent, Tool } from '../lib/tools';
import { McpServerDetailPage } from './McpServerDetailPage';

// Same harness style as AgentDetailPage.test.tsx: McpServerDetailPage hands
// its title + back link to the shell header via `usePageHeader`/
// `useLeaveGuard`, so a bare mount renders neither — mirror just enough of
// `AppShell`'s header to exercise the back link and its unsaved-changes
// guard the way a real click would.
function HeaderHarness({ children }: { children: ReactNode }) {
  const [header, setHeader] = useState<{ title: string; back?: string } | null>(null);
  const leaveGuardRef = useRef<((e: React.MouseEvent) => void) | null>(null);
  const setLeaveGuard = (guard: ((e: React.MouseEvent) => void) | null) => {
    leaveGuardRef.current = guard;
  };
  return (
    <PageHeaderContext.Provider value={setHeader}>
      <LeaveGuardContext.Provider value={setLeaveGuard}>
        <header>
          {header?.back && (
            <Link to={header.back} onClick={(e) => leaveGuardRef.current?.(e)}>
              {header.title}
            </Link>
          )}
        </header>
        {children}
      </LeaveGuardContext.Provider>
    </PageHeaderContext.Provider>
  );
}

const SERVER_ID = '01980000-0000-7000-8000-000000000009';

const server = (overrides: Partial<McpServer> = {}): McpServer => ({
  id: SERVER_ID,
  name: 'CRM tools',
  url: 'https://mcp.example.com/mcp',
  status: 'healthy',
  description: '',
  last_sync_at: '2026-07-31T10:00:00Z',
  last_error: null,
  tool_count: 2,
  auth_type: 'none',
  credential_id: null,
  auth_status: 'public',
  created_at: '2026-07-07T10:00:00',
  updated_at: '2026-07-07T10:00:00',
  ...overrides,
});

const tool = (overrides: Partial<Tool> = {}): Tool => ({
  id: '01980000-0000-7000-8000-000000000001',
  name: 'search_issues',
  description: 'Search issues in the tracker',
  kind: 'mcp_external',
  side_effecting: false,
  review_status: 'approved',
  mcp_server_id: SERVER_ID,
  mcp_server_name: 'CRM tools',
  endpoint: null,
  entrypoint: null,
  flow_id: null,
  input_schema: {},
  egress_allowlist: [],
  spec: { id: '01980000-0000-7000-8000-000000000001', kind: 'mcp_external', side_effecting: false },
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

const rollupItem = (overrides: Partial<McpServerRollupItem> = {}): McpServerRollupItem => ({
  server_id: SERVER_ID,
  tool_count: 2,
  needs_review_count: 0,
  side_effecting_count: 0,
  agents_using: 0,
  calls: 0,
  calls_by_day: [0, 0, 0, 0, 0, 0, 0],
  last_call_at: null,
  ...overrides,
});

function stubApi({
  serverData,
  tools = [],
  usage = [],
  rollupData,
  role = 'admin',
  serverStatus = 200,
}: {
  serverData?: McpServer;
  tools?: Tool[];
  usage?: McpServerUsageAgent[];
  rollupData?: McpServerRollup;
  role?: string;
  serverStatus?: number;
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
    if (url.match(/\/api\/mcp-servers\/[^/]+\/usage$/)) {
      return json({ items: usage });
    }
    if (url.includes('/api/mcp-servers/rollup')) {
      return json(rollupData ?? rollup(serverData ? [rollupItem({ tool_count: serverData.tool_count })] : []));
    }
    if (url.match(/\/api\/mcp-servers\/[^/]+$/) && init?.method === 'PATCH') {
      const body = JSON.parse(String(init.body)) as { description: string };
      return json({ ...(serverData ?? server()), description: body.description });
    }
    if (url.match(/\/api\/mcp-servers\/[^/]+$/) && init?.method === 'DELETE') {
      return json(null, 204);
    }
    if (url.match(/\/api\/mcp-servers\/[^/]+$/)) {
      return serverData ? json(serverData, serverStatus) : json({ code: 'not_found', message: 'nope' }, 404);
    }
    if (url.match(/\/api\/tools\/[^/]+$/) && init?.method === 'PATCH') {
      const body = JSON.parse(String(init.body)) as { side_effecting: boolean };
      const target = tools.find((t) => url.endsWith(t.id));
      return json({ ...(target ?? tool()), side_effecting: body.side_effecting });
    }
    if (url.includes('/api/tools')) return json({ items: tools, total: tools.length });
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
        <MemoryRouter initialEntries={[`/tools/servers/${SERVER_ID}`]}>
          <HeaderHarness>
            <Routes>
              <Route path="/tools/servers/:id" element={<McpServerDetailPage />} />
              <Route path="/tools" element={<p>Tools list</p>} />
            </Routes>
          </HeaderHarness>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

// Radix DropdownMenu (the overflow action menu) opens on pointerdown, not
// click — same trap ToolsPage.test.tsx documents.
function openMenu(trigger: HTMLElement) {
  fireEvent.pointerDown(trigger, { button: 0, pointerType: 'mouse' });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('McpServerDetailPage', () => {
  it('loads the server into the hero and About section', async () => {
    stubApi({ serverData: server({ description: 'Reads and writes tickets.' }) });
    mount();
    expect(await screen.findByText('CRM tools')).toBeTruthy();
    expect(screen.getByText('Reads and writes tickets.')).toBeTruthy();
    expect(screen.getByText('https://mcp.example.com/mcp')).toBeTruthy();
  });

  it('shows a skeleton while loading, then an error with Retry on failure', async () => {
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.startsWith('/api/auth/me')) return Promise.resolve(new Response(null, { status: 401 }));
      return Promise.resolve(new Response(JSON.stringify({ code: 'not_found', message: 'x' }), { status: 404 }));
    });
    vi.stubGlobal('fetch', fetchMock);
    mount();
    expect(await screen.findByText("Couldn’t load this server.")).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Retry' })).toBeTruthy();
  });

  it('groups tools by risk — Read-only, Asks a person, Changed — paused', async () => {
    stubApi({
      serverData: server({ tool_count: 3 }),
      tools: [
        tool({ id: 't-read', name: 'read_ticket', side_effecting: false, review_status: 'approved' }),
        tool({ id: 't-write', name: 'send_email', side_effecting: true, review_status: 'approved' }),
        tool({ id: 't-drift', name: 'delete_record', side_effecting: true, review_status: 'pending_review' }),
      ],
    });
    mount();
    expect(await screen.findByText('read_ticket')).toBeTruthy();
    // "Read-only · 1" and "Asks a person · 1" each match both the filter
    // chip and the group header — assert both render rather than picking one.
    expect(screen.getAllByText('Read-only · 1')).toHaveLength(2);
    expect(screen.getAllByText('Asks a person · 1')).toHaveLength(2);
    expect(screen.getByText('Changed — paused · 1')).toBeTruthy();
    expect(screen.getByText('send_email')).toBeTruthy();
    expect(screen.getByText('delete_record')).toBeTruthy();
  });

  it('shows the pending-review notice with the count of changed tools', async () => {
    stubApi({
      serverData: server({ status: 'pending_review', tool_count: 1 }),
      tools: [tool({ id: 't-drift', name: 'delete_record', review_status: 'pending_review' })],
    });
    mount();
    expect(await screen.findByText('1 tool changed and need your review.')).toBeTruthy();
    expect(screen.getByText(/Agents can.t use them until an admin re-approves the server\./)).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Approve changes' })).toBeTruthy();
  });

  it('still surfaces the notice and Approve changes when a tool needs review but the server itself reads healthy', async () => {
    // `mcp_sync.py` keeps `server.status` and each tool's `review_status` in
    // lockstep on every real sync — but nothing at the data layer enforces
    // that, and seed/fixture data can (and does, via
    // scripts/seed_agent_ui_scale.py) produce a server that reads "healthy"
    // with a tool still pending review. The action to resolve it must stay
    // reachable regardless of which signal is stale.
    stubApi({
      serverData: server({ status: 'healthy', tool_count: 1 }),
      tools: [tool({ id: 't-drift', name: 'delete_record', review_status: 'pending_review' })],
    });
    mount();
    expect(await screen.findByText('1 tool changed and need your review.')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Approve changes' })).toBeTruthy();
  });

  it('the notice\'s Review action isolates and scrolls to the Changed group, for when there are 20+ tools', async () => {
    const scrollSpy = vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(() => {});
    stubApi({
      serverData: server({ status: 'pending_review', tool_count: 2 }),
      tools: [
        tool({ id: 't-read', name: 'read_ticket', side_effecting: false, review_status: 'approved' }),
        tool({ id: 't-drift', name: 'delete_record', review_status: 'pending_review' }),
      ],
    });
    mount();
    expect(await screen.findByText('read_ticket')).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: 'Review' }));

    // The risk filter switches to "Changed" — the approved, read-only tool
    // drops out of view and the changed one stays, without the reader
    // having to find and click the filter chip themselves.
    await waitFor(() => expect(screen.queryByText('read_ticket')).toBeNull());
    expect(screen.getByText('delete_record')).toBeTruthy();
    await waitFor(() => expect(scrollSpy).toHaveBeenCalled());

    scrollSpy.mockRestore();
  });

  it('marks a tool read-only from its expanded row via PATCH', async () => {
    const t = tool({ id: 't-write', name: 'send_email', side_effecting: true });
    const fetchMock = stubApi({ serverData: server({ tool_count: 1 }), tools: [t] });
    mount();
    const row = await screen.findByText('send_email');
    fireEvent.click(row);
    const toggle = await screen.findByRole('switch');
    fireEvent.click(toggle);
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(
          (call: unknown[]) =>
            String(call[0]).endsWith(`/api/tools/${t.id}`) &&
            (call[1] as RequestInit | undefined)?.method === 'PATCH',
        ),
      ).toBe(true),
    );
  });

  it('edits the hero description inline and saves it, showing the sticky bar only while dirty', async () => {
    stubApi({ serverData: server({ description: 'Old text' }) });
    mount();
    const lede = await screen.findByText('Old text');
    fireEvent.click(lede);
    const input = screen.getByLabelText('Description');
    fireEvent.change(input, { target: { value: 'New text' } });
    fireEvent.keyDown(input, { key: 'Enter' });

    expect(await screen.findByText('You have unsaved changes.')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => expect(screen.queryByText('You have unsaved changes.')).toBeNull());
  });

  it('confirms before leaving with an unsaved description edit', async () => {
    const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(false);
    stubApi({ serverData: server({ description: 'Old text' }) });
    mount();
    const lede = await screen.findByText('Old text');
    fireEvent.click(lede);
    fireEvent.change(screen.getByLabelText('Description'), { target: { value: 'New text' } });
    fireEvent.keyDown(screen.getByLabelText('Description'), { key: 'Enter' });
    await screen.findByText('You have unsaved changes.');

    fireEvent.click(screen.getByRole('link', { name: 'MCP Server Details' }));
    expect(confirmSpy).toHaveBeenCalled();
    expect(screen.queryByText('Tools list')).toBeNull();
    confirmSpy.mockRestore();
  });

  describe('rail', () => {
    it('shows an empty state rather than zeroes when no agent uses this server', async () => {
      stubApi({ serverData: server(), usage: [] });
      mount();
      await screen.findByText('CRM tools');
      expect(await screen.findByText('Not used by any agent yet')).toBeTruthy();
    });

    it('lists agents using this server, linking to each', async () => {
      stubApi({
        serverData: server(),
        usage: [{ agent_id: 'a1', name: 'Support Lead' }],
      });
      mount();
      const link = await screen.findByRole('link', { name: 'Support Lead' });
      expect(link.getAttribute('href')).toBe('/agents/a1');
    });

    it('shows measured call activity from the rollup item', async () => {
      stubApi({
        serverData: server(),
        rollupData: rollup([rollupItem({ calls: 12, calls_by_day: [0, 0, 0, 0, 0, 0, 12], last_call_at: '2026-08-01T00:00:00Z' })]),
      });
      mount();
      expect(await screen.findByText('12')).toBeTruthy();
    });
  });

  describe('disconnect', () => {
    it('requires typing the server name when agents currently use it', async () => {
      stubApi({ serverData: server(), usage: [{ agent_id: 'a1', name: 'Support Lead' }] });
      mount();
      openMenu(await screen.findByLabelText('More actions for CRM tools'));
      fireEvent.click(await screen.findByText('Disconnect'));

      const dialog = await screen.findByRole('dialog');
      const confirmButton = within(dialog).getByRole('button', { name: 'Disconnect' });
      expect(confirmButton).toBeDisabled();
      fireEvent.change(within(dialog).getByRole('textbox'), { target: { value: 'CRM tools' } });
      expect(confirmButton).not.toBeDisabled();
    });
  });
});
