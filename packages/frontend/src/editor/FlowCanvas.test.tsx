import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { CanvasNode } from './convert';
import { EditorSidePanel } from './FlowCanvas';
import { DEFAULT_NODE_SETTINGS, type NodeInstance, type NodeManifest } from './types';

/* The crew chat bootstraps a conversation over fetch on mount and opens an
 * SSE stream; stub both so the panel mounts in jsdom. */
function stubChatApi() {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith('/api/conversations') && init?.method === 'POST') {
        return Promise.resolve(
          new Response(JSON.stringify({ id: 'conv-1', flow_id: 'flow-1' }), {
            status: 201,
            headers: { 'Content-Type': 'application/json' },
          }),
        );
      }
      return Promise.resolve(
        new Response(JSON.stringify({ items: [] }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }),
  );
  class FakeEventSource {
    addEventListener() {}
    close() {}
  }
  vi.stubGlobal('EventSource', FakeEventSource as unknown as typeof EventSource);
}

const AGENT_MANIFEST: NodeManifest = {
  name: 'tamtree.agent',
  display_name: 'Agent',
  description: 'Lead agent for a crew.',
  category: 'AI',
  kind: 'ai_root',
  inputs: [{ name: 'main', type: 'main', required: false }],
  outputs: [{ name: 'main', type: 'main', required: false }],
  params: [{ name: 'agent_id', label: 'Agent', type: 'agent_reference' }],
};

function agentNode(): CanvasNode {
  const instance: NodeInstance = {
    id: 'agent_1',
    type: 'tamtree.agent',
    type_version: 1,
    params: {},
    position: [0, 0],
    settings: DEFAULT_NODE_SETTINGS,
    credentials: {},
  };
  return {
    id: 'agent_1',
    type: 'tamtree',
    position: { x: 0, y: 0 },
    data: { instance, manifest: AGENT_MANIFEST, runStatus: 'idle' },
  };
}

function renderPanel(props: Partial<Parameters<typeof EditorSidePanel>[0]> = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <EditorSidePanel
          showCrewChat={false}
          flowId="flow-1"
          selected={null}
          selectedId={null}
          upstreamNames={[]}
          upstreamSteps={[]}
          pinnedData={{}}
          onParamChange={vi.fn()}
          onCredentialChange={vi.fn()}
          {...props}
        />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('EditorSidePanel', () => {
  it('crew with no selection shows the chat panel, not the inspector', () => {
    stubChatApi();
    renderPanel({ showCrewChat: true, selected: null, selectedId: null });

    expect(screen.getByText('Test your crew')).toBeInTheDocument();
    expect(screen.queryByRole('combobox', { name: 'Agent' })).not.toBeInTheDocument();
    expect(screen.queryByText(/select a step to configure/i)).not.toBeInTheDocument();
  });

  it('crew with an Agent node selected shows the inspector and hides the chat', () => {
    stubChatApi();
    renderPanel({
      showCrewChat: true,
      selected: agentNode(),
      selectedId: 'agent_1',
    });

    // The agent_reference picker (label "Agent") is reachable now.
    expect(screen.getByRole('combobox', { name: 'Agent' })).toBeInTheDocument();
    // The chat stays mounted but hidden so its conversation isn't reset.
    const chat = screen.getByText('Test your crew').closest('div.hidden');
    expect(chat).not.toBeNull();
  });

  it('pipeline always shows the inspector (empty state when nothing selected)', () => {
    renderPanel({ showCrewChat: false, selected: null, selectedId: null });
    expect(screen.getByText(/select a step to configure/i)).toBeInTheDocument();
    expect(screen.queryByText('Test your crew')).not.toBeInTheDocument();
  });

  it('crew selection offers no "run from here" affordance', () => {
    stubChatApi();
    renderPanel({
      showCrewChat: true,
      selected: agentNode(),
      selectedId: 'agent_1',
      onRunFrom: vi.fn(),
    });
    expect(screen.queryByText(/run from here/i)).not.toBeInTheDocument();
  });
});
