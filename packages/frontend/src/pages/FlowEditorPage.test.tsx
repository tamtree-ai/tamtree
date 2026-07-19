import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ToastProvider } from '../components/ui/toast';
import type { FlowDefinition, NodeManifest } from '../editor/types';
import { DEFAULT_NODE_SETTINGS } from '../editor/types';
import type { StudioFlow } from '../lib/flows';
import { FlowEditorPage } from './FlowEditorPage';

const MANIFESTS: NodeManifest[] = [
  {
    name: 'tamtree.agent',
    display_name: 'Agent',
    description: 'Lead agent for a crew.',
    category: 'AI',
    kind: 'ai_root',
    inputs: [{ name: 'main', type: 'main', required: false }],
    outputs: [{ name: 'main', type: 'main', required: false }],
    params: [{ name: 'agent_id', label: 'Agent', type: 'agent_reference' }],
  },
  {
    name: 'tamtree.manual_trigger',
    display_name: 'Manual trigger',
    description: 'Starts the flow.',
    category: 'Core',
    kind: 'trigger',
    inputs: [],
    outputs: [{ name: 'main', type: 'main', required: false }],
    params: [],
  },
  {
    name: 'tamtree.set',
    display_name: 'Set fields',
    description: 'Sets fields.',
    category: 'Core',
    kind: 'action',
    inputs: [{ name: 'main', type: 'main', required: false }],
    outputs: [{ name: 'main', type: 'main', required: false }],
    params: [],
  },
];

function node(id: string, type: string): FlowDefinition['nodes'][number] {
  return {
    id,
    type,
    type_version: 1,
    params: {},
    position: [0, 0],
    settings: DEFAULT_NODE_SETTINGS,
    credentials: {},
  };
}

function flow(flowType: 'pipeline' | 'crew'): StudioFlow {
  const rootType = flowType === 'crew' ? 'tamtree.agent' : 'tamtree.manual_trigger';
  return {
    id: 'flow-1',
    name: flowType === 'crew' ? 'Support crew' : 'Nightly sync',
    flow_type: flowType,
    definition: {
      api_version: 'tamtree.dev/v1',
      flow_type: flowType,
      nodes: [node('root_1', rootType)],
      connections: [],
      nodes_in_order: ['root_1'],
    } as unknown as FlowDefinition,
    published_version: 0,
    is_active: false,
    publish_status: 'idle',
    folder_id: null,
    tags: [],
    created_at: '2026-07-18T00:00:00Z',
    updated_at: '2026-07-18T00:00:00Z',
  };
}

function crewMissingLead(): StudioFlow {
  return {
    ...flow('crew'),
    name: 'Crew without a lead',
    definition: {
      api_version: 'tamtree.dev/v1',
      flow_type: 'crew',
      nodes: [node('step_1', 'tamtree.set')],
      connections: [],
      nodes_in_order: ['step_1'],
    } as unknown as FlowDefinition,
  };
}

/* The editor loads the flow + node-types over fetch, and a crew mounts the chat
 * panel (bootstraps a conversation, opens SSE). Stub all three so the page
 * mounts in jsdom, plus ResizeObserver for React Flow. */
function stubApi(current: StudioFlow) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const json = (body: unknown, status = 200) =>
        Promise.resolve(
          new Response(JSON.stringify(body), {
            status,
            headers: { 'Content-Type': 'application/json' },
          }),
        );
      if (url.endsWith('/api/node-types')) return json({ items: MANIFESTS });
      if (url.endsWith('/api/flows/flow-1')) return json(current);
      if (url.endsWith('/api/conversations') && init?.method === 'POST')
        return json({ id: 'conv-1', flow_id: 'flow-1' }, 201);
      return json({ items: [] });
    }),
  );
  class FakeEventSource {
    addEventListener() {}
    close() {}
  }
  vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
  class ResizeObserverStub {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
  globalThis.ResizeObserver = ResizeObserverStub as unknown as typeof ResizeObserver;
}

function renderEditor() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <MemoryRouter initialEntries={['/flows/flow-1/edit']}>
          <Routes>
            <Route path="/flows/:id/edit" element={<FlowEditorPage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('FlowEditorPage run affordance (Task 1.1, DoD-2)', () => {
  it('a pipeline offers Test run', async () => {
    stubApi(flow('pipeline'));
    renderEditor();
    expect(await screen.findByRole('button', { name: /test run/i })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /test chat/i })).not.toBeInTheDocument();
  });

  it('a crew offers Test chat and never a Test run', async () => {
    stubApi(flow('crew'));
    renderEditor();
    expect(await screen.findByRole('button', { name: /test chat/i })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /test run/i })).not.toBeInTheDocument();
  });

  it('Test chat focuses the crew chat input', async () => {
    stubApi(flow('crew'));
    renderEditor();
    const button = await screen.findByRole('button', { name: /test chat/i });
    const input = await screen.findByPlaceholderText('Send a message…');
    expect(input).not.toHaveFocus();
    fireEvent.click(button);
    await waitFor(() => expect(input).toHaveFocus());
  });

  it('a crew with no Agent lead surfaces the fix in the header and blocks Publish (DoD-1)', async () => {
    stubApi(crewMissingLead());
    renderEditor();
    expect(await screen.findByText(/add an Agent to this crew/)).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole('button', { name: 'Publish' })).toBeDisabled());
  });
});
