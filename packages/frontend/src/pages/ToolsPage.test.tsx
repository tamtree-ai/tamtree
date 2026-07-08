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
  created_at: '2026-07-07T10:00:00',
  updated_at: '2026-07-07T10:00:00',
  ...overrides,
});

function stubApi(tools: Tool[], servers: McpServer[] = []) {
  const json = (body: unknown, status = 200) =>
    Promise.resolve(
      new Response(JSON.stringify(body), {
        status,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith('/api/tools')) return json({ items: tools });
    if (url.endsWith('/api/mcp-servers') && init?.method === 'POST') {
      return json(server({ name: 'New server' }), 201);
    }
    if (url.endsWith('/api/mcp-servers')) return json({ items: servers });
    return json({ items: [] });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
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
    expect(screen.getByText('Needs approval')).toBeInTheDocument();
    expect(screen.getByText('Read-only')).toBeInTheDocument();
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
      tool({ id: 't2', name: 'weekly_digest', flow_id: 'f1', kind: 'native', entrypoint: 'run_digest' }),
    ]);
    mount();
    expect(await screen.findByText('search_crm')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', { name: /From MCP servers/ }));
    expect(screen.getByText('search_crm')).toBeInTheDocument();
    // The workflow tool leaves the catalog table but stays in the share card.
    expect(screen.getAllByText('weekly_digest')).toHaveLength(1);
    fireEvent.click(screen.getByRole('tab', { name: /Workflows as tools/ }));
    expect(screen.queryByText('search_crm')).not.toBeInTheDocument();
    expect(screen.getAllByText('weekly_digest')).toHaveLength(2);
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
