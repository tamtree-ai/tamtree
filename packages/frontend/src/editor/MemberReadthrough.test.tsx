import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

import type { Agent } from '../lib/agents';
import { MEMBER_READTHROUGH_EMPTY_MESSAGE } from './member-readthrough';
import { MemberReadthrough } from './MemberReadthrough';
import type { MemberRecord } from './members-projection';

const AGENT: Agent = {
  id: 'agent_1',
  name: 'Billing Specialist',
  description: null,
  version: 2,
  instructions: 'Handle billing.',
  model_profile_id: 'm1',
  model_profile_name: 'Claude Sonnet',
  persona_id: null,
  persona_name: 'Formal',
  policy_ids: [],
  allow_general_subagents: false,
  memory_mode: 'none',
  model_tier: null,
  skill_version_ids: ['s1'],
  tool_ids: ['orders'],
  knowledge_base_ids: [],
  tools: [],
  skills: [],
  knowledge: [],
  created_at: '2026-07-20T10:00:00',
  updated_at: '2026-07-20T10:00:00',
};

function setup(member: MemberRecord, handlers: Partial<Parameters<typeof MemberReadthrough>[0]> = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const json = (body: unknown) =>
    Promise.resolve(
      new Response(JSON.stringify(body), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith(`/api/agents/${AGENT.id}`)) return json(AGENT);
      if (url.includes('/api/tools')) {
        // The strip bulk-gets the member's own ids now (`?ids=`), so the stub
        // answers the way the server does rather than handing back a catalog.
        const ids = new URL(url, 'http://x').searchParams.getAll('ids');
        const items = [
          { id: 'orders', name: 'orders', side_effecting: false },
          { id: 'refunds', name: 'refunds', side_effecting: true },
        ].filter((tool) => ids.length === 0 || ids.includes(tool.id));
        return json({ items, total: items.length });
      }
      if (url.endsWith('/api/personas')) return json({ items: [{ id: 'p1', name: 'Support voice' }] });
      return json({ items: [] });
    }),
  );
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <MemberReadthrough member={member} {...handlers} />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('MemberReadthrough', () => {
  it('teaches rather than accuses a member that has nothing yet', () => {
    setup({ name: 'Member 1' });
    expect(screen.getByText(MEMBER_READTHROUGH_EMPTY_MESSAGE)).toBeInTheDocument();
  });

  it('renders the member’s own facets as buttons, not links', async () => {
    setup({ name: 'Researcher', tool_ids: ['orders', 'refunds'] });

    const tools = await screen.findByRole('button', { name: /Tools: 2 tools · 1 needs approval/ });
    expect(tools).toBeInTheDocument();
    // An inline facet has no agent page behind it — a link to nowhere would be
    // a worse affordance than a button.
    expect(screen.queryByRole('link', { name: /Tools:/ })).not.toBeInTheDocument();
  });

  it('asks the inspector to focus the facet an inline tile names', async () => {
    const onFocusFacet = vi.fn();
    setup({ tool_ids: ['orders'] }, { onFocusFacet });

    fireEvent.click(await screen.findByRole('button', { name: /Tools:/ }));
    expect(onFocusFacet).toHaveBeenCalledWith(expect.objectContaining({ kind: 'tools' }));
  });

  it('opens the based-on agent’s drawer for an inherited facet, keeping the link', async () => {
    const onOpenAgentFacet = vi.fn();
    const onFocusFacet = vi.fn();
    setup({ agent_id: 'agent_1' }, { onOpenAgentFacet, onFocusFacet });

    // Waits for the agent GET, which is what turns the tiles inherited.
    const skills = await screen.findByRole('link', { name: /Skills: 1 skill/ });
    expect(skills).toHaveAttribute('href', '/agents/agent_1#agent-skills');

    fireEvent.click(skills);
    expect(onOpenAgentFacet).toHaveBeenCalledWith('agent_1', expect.objectContaining({ kind: 'skills' }));
    expect(onFocusFacet).not.toHaveBeenCalled();
  });

  it('routes an overridden facet to the inspector even on a based-on member', async () => {
    const onOpenAgentFacet = vi.fn();
    const onFocusFacet = vi.fn();
    setup({ agent_id: 'agent_1', tool_ids: ['refunds'] }, { onOpenAgentFacet, onFocusFacet });

    await waitFor(() =>
      expect(screen.getByRole('link', { name: /Skills: 1 skill/ })).toBeInTheDocument(),
    );
    fireEvent.click(screen.getByRole('button', { name: /Tools: 1 tool · 1 needs approval/ }));

    expect(onFocusFacet).toHaveBeenCalledWith(expect.objectContaining({ kind: 'tools' }));
    expect(onOpenAgentFacet).not.toHaveBeenCalled();
  });

  it('shows the member’s own facets on first paint, before either fetch lands', () => {
    // Blanking the strip on every selection until the agent GET resolves would
    // make the canvas feel broken; the member's own tools are already true.
    // (The approval count arrives with the tools catalog a tick later.)
    setup({ agent_id: 'agent_1', tool_ids: ['refunds'] });
    expect(screen.getByRole('button', { name: /Tools: 1 tool/ })).toBeInTheDocument();
  });
});
