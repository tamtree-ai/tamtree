import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { NodeManifest, PortSpec } from '../editor/types';
import {
  crewStarterDefinition,
  pipelineStarterDefinition,
  starterDefinitionFor,
} from './FlowsPage';

function port(name: string, type: PortSpec['type']): PortSpec {
  return { name, type, required: false, max_connections: null };
}

function manifest(overrides: Partial<NodeManifest> & { name: string }): NodeManifest {
  return {
    display_name: overrides.name,
    description: '',
    category: 'Core',
    kind: 'action',
    inputs: [port('main', 'main')],
    outputs: [port('main', 'main')],
    params: [],
    ...overrides,
  };
}

const manifests = new Map<string, NodeManifest>(
  [
    manifest({ name: 'tamtree.manual_trigger', kind: 'trigger', inputs: [] }),
    manifest({ name: 'tamtree.agent', kind: 'ai_root', category: 'AI' }),
  ].map((entry) => [entry.name, entry]),
);

describe('FlowsPage starters', () => {
  it('builds a pipeline draft with a manual trigger', () => {
    const definition = pipelineStarterDefinition(manifests);
    expect(definition.flow_type).toBe('pipeline');
    expect(definition.nodes).toHaveLength(1);
    expect(definition.nodes[0]?.type).toBe('tamtree.manual_trigger');
  });

  it('builds a crew draft with an Agent root and no trigger', () => {
    const definition = crewStarterDefinition(manifests);
    expect(definition.flow_type).toBe('crew');
    expect(definition.nodes).toHaveLength(1);
    expect(definition.nodes[0]?.type).toBe('tamtree.agent');
  });

  it('routes starterDefinitionFor by workflow kind', () => {
    expect(starterDefinitionFor('pipeline', manifests).flow_type).toBe('pipeline');
    expect(starterDefinitionFor('crew', manifests).flow_type).toBe('crew');
  });
});

function stubFlowsApi() {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith('/api/node-types')) {
      return Promise.resolve(
        new Response(JSON.stringify({ items: [...manifests.values()] }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    if (url.endsWith('/api/flows') && init?.method === 'POST') {
      const body = JSON.parse(String(init.body)) as {
        flow_type: string;
        definition: { flow_type: string };
      };
      return Promise.resolve(
        new Response(
          JSON.stringify({
            id: 'flow-new',
            name: 'Untitled workflow',
            flow_type: body.flow_type,
            definition: body.definition,
            published_version: 0,
            is_active: false,
            publish_status: 'idle',
            created_at: '2026-07-07T10:00:00',
            updated_at: '2026-07-07T10:00:00',
          }),
          { status: 201, headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }
    return Promise.resolve(
      new Response(JSON.stringify({ items: [] }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

afterEach(() => vi.unstubAllGlobals());

describe('FlowsPage create dialog', () => {
  it('posts flow_type crew when AI crew is chosen', async () => {
    const fetchMock = stubFlowsApi();
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { FlowsPage } = await import('./FlowsPage');

    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={['/flows']}>
          <FlowsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'New workflow' })).toBeEnabled();
    });
    fireEvent.click(screen.getByRole('button', { name: 'New workflow' }));
    fireEvent.click(screen.getByRole('button', { name: /AI crew/i }));
    fireEvent.click(screen.getByRole('button', { name: 'Create & open canvas' }));

    await vi.waitFor(() => {
      const post = fetchMock.mock.calls.find(
        ([, init]) => String(init?.method) === 'POST' && String(init?.body).includes('crew'),
      );
      expect(post).toBeTruthy();
    });

    const postCall = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST');
    const body = JSON.parse(String(postCall?.[1]?.body)) as {
      flow_type: string;
      definition: { flow_type: string; nodes: { type: string }[] };
    };
    expect(body.flow_type).toBe('crew');
    expect(body.definition.flow_type).toBe('crew');
    expect(body.definition.nodes[0]?.type).toBe('tamtree.agent');
  });
});
