import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

import type { AgentDrift } from '../lib/flows';
import { AgentDriftContext, AgentReferenceControl } from './AgentReferenceControl';

const DRIFT: AgentDrift = {
  place: 'lead',
  node_id: 'lead',
  member_index: null,
  agent_id: 'ag-1',
  agent_name: 'Research Lead',
  pinned_version: 2,
  current_version: 3,
};

function renderControl(
  value: string,
  { drift = [] }: { drift?: AgentDrift[] } = {},
) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ items: [{ id: 'ag-1', name: 'Research Lead' }] }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    ),
  );
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <AgentDriftContext.Provider value={drift}>
          <AgentReferenceControl value={value} onChange={vi.fn()} />
        </AgentDriftContext.Provider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('AgentReferenceControl', () => {
  /* CE20: the draft already uses the newer version; the live workflow does
     not until it is published, and the picker says so. */
  it('says when the live workflow runs an older version of this agent', () => {
    renderControl('ag-1', { drift: [DRIFT] });
    expect(screen.getByRole('status')).toHaveTextContent(
      'Research Lead has a newer version (v3). The live workflow runs v2 until you publish.',
    );
  });

  it('says nothing for an agent the live workflow is current on', () => {
    renderControl('ag-2', { drift: [DRIFT] });
    expect(screen.queryByRole('status')).not.toBeInTheDocument();
  });

  it('links to the agent page, in a new tab', () => {
    renderControl('ag-1');
    expect(screen.getByRole('link', { name: 'Edit this agent' })).toHaveAttribute(
      'href',
      '/agents/ag-1',
    );
  });
});
