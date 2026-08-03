import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

import type { Agent } from '../lib/agents';
import { AgentReadthrough } from './AgentReadthrough';
import { READTHROUGH_EMPTY_MESSAGE } from './agent-readthrough';

const AGENT: Agent = {
  id: 'agent_1',
  name: 'Support Lead',
  description: null,
  version: 3,
  instructions: 'Be helpful.',
  model_profile_id: 'm1',
  model_profile_name: 'Claude Sonnet',
  persona_id: null,
  persona_name: null,
  policy_ids: ['p1'],
  allow_general_subagents: false,
  memory_mode: 'long_term',
  model_tier: null,
  skill_version_ids: ['s1', 's2'],
  tool_ids: ['orders', 'refunds'],
  knowledge_base_ids: [],
  // The D-AI4 summaries the server sends alongside the ids — where the strip's
  // approval count comes from now, instead of the whole workspace catalog.
  tools: [
    {
      id: 'orders',
      name: 'orders',
      description: '',
      side_effecting: false,
      review_status: 'approved',
      mcp_server_id: null,
      mcp_server_name: null,
      kind: 'native',
      allow_autonomous: false,
    },
    {
      id: 'refunds',
      name: 'refunds',
      description: '',
      side_effecting: true,
      review_status: 'approved',
      mcp_server_id: null,
      mcp_server_name: null,
      kind: 'native',
      allow_autonomous: false,
    },
  ],
  skills: [],
  knowledge: [],
  created_at: '2026-07-19T10:00:00',
  updated_at: '2026-07-19T10:00:00',
};

function setup(agentId: string | null, agent: Agent = AGENT) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const json = (body: unknown) =>
    Promise.resolve(
      new Response(JSON.stringify(body), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.endsWith(`/api/agents/${agent.id}`)) return json(agent);
    return json({ items: [] });
  });
  vi.stubGlobal('fetch', fetchMock);
  return {
    ...render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <AgentReadthrough agentId={agentId} />
        </MemoryRouter>
      </QueryClientProvider>,
    ),
    fetchMock,
  };
}

describe('AgentReadthrough', () => {
  it('shows the empty-state tile before a lead agent is chosen', () => {
    setup(null);
    expect(screen.getByText(READTHROUGH_EMPTY_MESSAGE)).toBeInTheDocument();
  });

  it('renders a labelled tile per facet, linking into the agent detail sections', async () => {
    setup('agent_1');
    // Waits for the agent GET to resolve into tiles.
    const model = await screen.findByRole('link', { name: /Model: Claude Sonnet/ });
    expect(model).toHaveAttribute('href', '/agents/agent_1#agent-model');

    const tools = screen.getByRole('link', { name: /Tools: 2 tools · 1 needs approval/ });
    expect(tools).toHaveAttribute('href', '/agents/agent_1#agent-tools');

    expect(screen.getByRole('link', { name: /Memory: Full long-term memory/ })).toBeInTheDocument();
    // Empty facets still render (muted) and link to their section to add some.
    const knowledge = screen.getByRole('link', { name: /Knowledge: No knowledge yet/ });
    expect(knowledge).toHaveAttribute('href', '/agents/agent_1#agent-knowledge');
  });

  it('surfaces the side-effecting approval count from the agent’s own summaries', async () => {
    const { fetchMock } = setup('agent_1');
    await waitFor(() =>
      expect(
        screen.getByRole('link', { name: /Tools: 2 tools · 1 needs approval/ }),
      ).toBeInTheDocument(),
    );
    // And without asking for the tool catalog at all: the agent payload already
    // carried `side_effecting` for the two tools it has attached.
    expect(fetchMock.mock.calls.map(([input]) => String(input))).not.toContain('/api/tools');
  });
});
