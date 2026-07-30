import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { Agent } from '../lib/agents';
import { AgentsPage } from './AgentsPage';

const agent = (overrides: Partial<Agent>): Agent => ({
  id: '01980000-0000-7000-8000-000000000001',
  name: 'Support Lead',
  description: null,
  version: 1,
  instructions: 'Help customers.',
  model_profile_id: null,
  model_profile_name: 'Claude Sonnet',
  persona_id: null,
  persona_name: null,
  policy_ids: [],
  allow_general_subagents: false,
  memory_mode: 'long_term',
  model_tier: null,
  skill_version_ids: [],
  tool_ids: [],
  knowledge_base_ids: [],
  tools: [],
  skills: [],
  knowledge: [],
  created_at: '2026-07-08T10:00:00',
  updated_at: '2026-07-08T10:00:00',
  ...overrides,
});

function stubApi(items: Agent[]) {
  const fetchMock = vi.fn().mockImplementation((_input: RequestInfo | URL, init?: RequestInit) => {
    if (init?.method === 'POST') {
      return Promise.resolve(
        new Response(JSON.stringify(agent({ id: 'new', name: 'Returns Helper' })), {
          status: 201,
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
      <MemoryRouter initialEntries={['/agents']}>
        <AgentsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('AgentsPage', () => {
  it('lists agents with model and version', async () => {
    stubApi([
      agent({}),
      agent({ id: '01980000-0000-7000-8000-000000000002', name: 'Billing', version: 3 }),
    ]);
    mount();

    expect(await screen.findByText('Support Lead', { selector: 'td' })).toBeTruthy();
    expect(screen.getByText('Billing')).toBeTruthy();
    expect(screen.getAllByText('Claude Sonnet', { selector: 'td' }).length).toBeGreaterThan(0);
    expect(screen.getByText('v3')).toBeTruthy();
  });

  it('shows the empty state before any agent exists', async () => {
    stubApi([]);
    mount();
    expect(await screen.findByText('No agents yet.')).toBeTruthy();
    expect(screen.getByText('Create your first agent')).toBeTruthy();
  });

  it('creates an agent from the add form', async () => {
    const fetchMock = stubApi([]);
    mount();
    fireEvent.click(await screen.findByText('New agent'));
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Returns Helper' } });
    fireEvent.change(screen.getByLabelText('What should this agent do?'), {
      target: { value: 'Handle returns.' },
    });
    fireEvent.click(screen.getByText('Create agent'));

    const post = await vi.waitFor(() => {
      const call = fetchMock.mock.calls.find(
        ([, init]) => (init as RequestInit)?.method === 'POST',
      );
      expect(call).toBeTruthy();
      return call!;
    });
    const body = JSON.parse(String((post[1] as RequestInit).body));
    expect(body).toEqual({ name: 'Returns Helper', instructions: 'Handle returns.' });
  });
});
