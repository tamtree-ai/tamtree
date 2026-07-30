import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { McpServer, Tool } from '../lib/tools';
import { ToolsPage } from './ToolsPage';

const tool = (overrides: Partial<Tool>): Tool => ({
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
  ...overrides,
});

const server = (overrides: Partial<McpServer>): McpServer => ({
  id: '01980000-0000-7000-8000-000000000009',
  name: 'CRM tools',
  url: 'https://mcp.example.com/mcp',
  status: 'healthy',
  last_sync_at: '2026-07-07T10:00:00',
  last_error: null,
  tool_count: 3,
  auth_type: 'none',
  credential_id: null,
  created_at: '2026-07-07T10:00:00',
  updated_at: '2026-07-07T10:00:00',
  ...overrides,
});

function stubApi(tools: Tool[], servers: McpServer[] = [], role?: string) {
  const json = (body: unknown, status = 200) =>
    Promise.resolve(
      new Response(JSON.stringify(body), {
        status,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.includes('/api/auth/me')) {
      return role ? json({ id: 'u1', email: 'a@b.c', name: 'A', workspace_id: 'w', workspace_name: 'W', role }) : json({ error: { code: 'unauthorized', message: 'no' } }, 401);
    }
    if (url.includes('/api/tools')) return json({ items: tools });
    if (url.endsWith('/api/mcp-servers') && init?.method === 'POST') {
      return json(server({ name: 'New server' }), 201);
    }
    if (url.endsWith('/api/mcp-servers')) return json({ items: servers });
    return json({ items: [] });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

// Radix Tabs (task 6.1) switches on mousedown, not click — a bare
// fireEvent.click never dispatches mousedown.
function selectTab(name: RegExp) {
  const tab = screen.getByRole('tab', { name });
  fireEvent.mouseDown(tab, { button: 0 });
  fireEvent.click(tab);
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/tools']}>
        <ToolsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('ToolsPage', () => {
  it('lists tools with source and risk badges', async () => {
    stubApi([
      tool({
        id: 't1',
        name: 'search_issues',
        mcp_server_id: 's1',
        mcp_server_name: 'crm.acme.internal',
      }),
      tool({ id: 't2', name: 'issue_refund', side_effecting: true }),
    ]);
    mount();
    expect(await screen.findByText('search_issues')).toBeInTheDocument();
    expect(screen.getByText('MCP · crm.acme.internal')).toBeInTheDocument();
    // "Needs approval" / "Read-only" appear both as risk filters and as badges.
    expect(screen.getAllByText('Needs approval').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Read-only').length).toBeGreaterThan(0);
  });

  it('searches the catalog by name', async () => {
    stubApi([
      tool({ id: 't1', name: 'search_crm' }),
      tool({ id: 't2', name: 'send_email' }),
    ]);
    mount();
    expect(await screen.findByText('search_crm')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Search tools'), { target: { value: 'email' } });
    expect(screen.queryByText('search_crm')).not.toBeInTheDocument();
    expect(screen.getByText('send_email')).toBeInTheDocument();
  });

  it('opens the inspector drawer when a tool row is clicked', async () => {
    stubApi([
      tool({
        id: 't1',
        name: 'search_crm',
        input_schema: {
          type: 'object',
          properties: { query: { type: 'string', description: 'what to look up' } },
          required: ['query'],
        },
      }),
    ]);
    mount();
    fireEvent.click(await screen.findByText('search_crm'));
    expect(await screen.findByText('Test this tool')).toBeInTheDocument();
    expect(screen.getByText('what to look up')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Run' })).toBeInTheDocument();
  });

  it('shows the empty state with a connect call-to-action', async () => {
    stubApi([]);
    mount();
    expect(await screen.findByText('No tools yet.')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Connect your first MCP server' }));
    expect(screen.getByLabelText('Server URL')).toBeInTheDocument();
  });

  it('connects an MCP server through the form', async () => {
    const fetchMock = stubApi([]);
    mount();
    await screen.findByText('No tools yet.');
    fireEvent.click(screen.getByRole('button', { name: 'Connect MCP server' }));
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'CRM tools' } });
    fireEvent.change(screen.getByLabelText('Server URL'), {
      target: { value: 'https://mcp.example.com/mcp' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Connect & sync' }));
    await vi.waitFor(() => {
      const posted = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST');
      expect(posted).toBeDefined();
      expect(JSON.parse(String(posted?.[1]?.body))).toEqual({
        name: 'CRM tools',
        url: 'https://mcp.example.com/mcp',
        auth_type: 'none',
      });
    });
  });

  it('sends API-key auth when connecting a private server', async () => {
    const fetchMock = stubApi([]);
    mount();
    await screen.findByText('No tools yet.');
    fireEvent.click(screen.getByRole('button', { name: 'Connect MCP server' }));
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Private' } });
    fireEvent.change(screen.getByLabelText('Server URL'), {
      target: { value: 'https://mcp.example.com/mcp' },
    });
    fireEvent.change(screen.getByLabelText('Authentication'), { target: { value: 'api_key' } });
    fireEvent.change(screen.getByLabelText('API key'), { target: { value: 'sek-123' } });
    fireEvent.click(screen.getByRole('button', { name: 'Connect & sync' }));
    await vi.waitFor(() => {
      const posted = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST');
      expect(JSON.parse(String(posted?.[1]?.body))).toEqual({
        name: 'Private',
        url: 'https://mcp.example.com/mcp',
        auth_type: 'api_key',
        auth: { api_key: 'sek-123' },
      });
    });
  });

  it('surfaces a connect failure in plain language', async () => {
    const json = (body: unknown, status = 200) =>
      Promise.resolve(
        new Response(JSON.stringify(body), {
          status,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.endsWith('/api/mcp-servers') && init?.method === 'POST') {
          return json({ error: { code: 'upstream_error', message: 'MCP sync failed' } }, 502);
        }
        return json({ items: [] });
      }),
    );
    mount();
    fireEvent.click(screen.getByRole('button', { name: 'Connect MCP server' }));
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Bad' } });
    fireEvent.change(screen.getByLabelText('Server URL'), {
      target: { value: 'https://bad.example.com' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Connect & sync' }));
    expect(await screen.findByText(/Couldn.t connect/)).toBeInTheDocument();
  });

  it('filters the catalog when switching tabs', async () => {
    stubApi([
      tool({ id: 't1', name: 'search_crm', mcp_server_id: 's1', mcp_server_name: 'CRM' }),
      tool({ id: 't2', name: 'weekly_digest', flow_id: 'f1', kind: 'workflow', entrypoint: 'run_digest' }),
    ]);
    mount();
    expect(await screen.findByText('search_crm')).toBeInTheDocument();
    selectTab(/From MCP servers/);
    expect(screen.getByText('search_crm')).toBeInTheDocument();
    // The workflow tool leaves the catalog table but stays in the share card.
    expect(screen.getAllByText('weekly_digest')).toHaveLength(1);
    selectTab(/Workflows as tools/);
    expect(screen.queryByText('search_crm')).not.toBeInTheDocument();
    expect(screen.getAllByText('weekly_digest')).toHaveLength(2);
  });

  it('warns when tools need review', async () => {
    stubApi([
      tool({ id: 't1', name: 'ok_tool' }),
      tool({ id: 't2', name: 'drifted_tool', review_status: 'pending_review' }),
    ]);
    mount();
    expect(await screen.findByText(/need your review/)).toBeInTheDocument();
    // The drifted tool is kept out of the usable catalog table.
    expect(screen.queryByText('drifted_tool')).not.toBeInTheDocument();
  });

  it('shows connected servers with pending review and approve action', async () => {
    stubApi(
      [],
      [
        server({ id: 's1', name: 'crm.acme.internal', status: 'healthy' }),
        server({ id: 's2', name: 'mcp.weathertools.dev', status: 'pending_review' }),
      ],
    );
    mount();
    expect(await screen.findByText('crm.acme.internal')).toBeInTheDocument();
    expect(screen.getByText('Healthy')).toBeInTheDocument();
    expect(screen.getByText('Review changes')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Approve changes' })).toBeInTheDocument();
  });

  it('explains the /v1/mcp endpoint for sharing workflows', async () => {
    stubApi([tool({ id: 't1', name: 'weekly_digest', flow_id: 'f1', entrypoint: 'run_digest' })]);
    mount();
    expect(await screen.findByText('run_digest')).toBeInTheDocument();
    expect(screen.getByText('Share your workflows as tools')).toBeInTheDocument();
    expect(screen.getByText(/\/v1\/mcp$/)).toBeInTheDocument();
    expect(screen.getByText('Exposed')).toBeInTheDocument();
  });
});
