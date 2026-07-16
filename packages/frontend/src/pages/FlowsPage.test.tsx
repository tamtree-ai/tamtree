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

function stubOrganizeApi() {
  const flowRow = {
    id: 'flow-1',
    name: 'Support triage',
    flow_type: 'pipeline',
    definition: { flow_type: 'pipeline', nodes: [], connections: [] },
    published_version: 1,
    is_active: true,
    publish_status: 'idle',
    folder_id: null,
    tags: [],
    created_at: '2026-07-01T10:00:00',
    updated_at: '2026-07-01T10:00:00',
  };
  const json = (body: unknown, status = 200) =>
    new Response(JSON.stringify(body), {
      status,
      headers: { 'Content-Type': 'application/json' },
    });
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input).split('?')[0];
    if (path.endsWith('/api/node-types')) return Promise.resolve(json({ items: [] }));
    if (path.endsWith('/api/folders'))
      return Promise.resolve(
        json({
          items: [
            {
              id: 'folder-1',
              name: 'Operations',
              parent_id: null,
              project_id: null,
              created_at: '2026-07-01T10:00:00',
              updated_at: '2026-07-01T10:00:00',
            },
          ],
        }),
      );
    if (path.endsWith('/api/tags'))
      return Promise.resolve(
        json({ items: [{ id: 'tag-1', name: 'production', created_at: '2026-07-01T10:00:00' }] }),
      );
    if (path.endsWith('/api/flows/flow-1/organization') && init?.method === 'PUT')
      return Promise.resolve(
        json({ ...flowRow, folder_id: 'folder-1', tags: [{ id: 'tag-1', name: 'production' }] }),
      );
    if (path.endsWith('/api/flows')) return Promise.resolve(json({ items: [flowRow] }));
    return Promise.resolve(json({ items: [] }));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

describe('FlowsPage organize dialog', () => {
  it('files a flow into a folder and toggles a tag via a full-set PUT', async () => {
    const fetchMock = stubOrganizeApi();
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { FlowsPage } = await import('./FlowsPage');

    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={['/flows']}>
          <FlowsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    fireEvent.click(await screen.findByRole('button', { name: 'Organize' }));
    fireEvent.change(await screen.findByLabelText('Folder'), {
      target: { value: 'folder-1' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'production' }));
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    await waitFor(() => {
      const put = fetchMock.mock.calls.find(
        ([url, init]) =>
          String(url).endsWith('/api/flows/flow-1/organization') &&
          (init as RequestInit | undefined)?.method === 'PUT',
      );
      expect(put).toBeTruthy();
      expect(JSON.parse(String((put![1] as RequestInit).body))).toEqual({
        folder_id: 'folder-1',
        tag_ids: ['tag-1'],
      });
    });
    // the dialog closes on success
    await waitFor(() => expect(screen.queryByText('Organize workflow')).toBeNull());
  });

  it('filters the list by folder', async () => {
    const fetchMock = stubOrganizeApi();
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { FlowsPage } = await import('./FlowsPage');

    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={['/flows']}>
          <FlowsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    await screen.findByRole('option', { name: 'Operations' });
    fireEvent.change(screen.getByLabelText('Filter by folder'), {
      target: { value: 'folder-1' },
    });
    await waitFor(() => {
      const filtered = fetchMock.mock.calls.find(([url]) =>
        String(url).includes('/api/flows?folder_id=folder-1'),
      );
      expect(filtered).toBeTruthy();
    });
  });
});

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

describe('FlowsPage duplicate', () => {
  it('posts to the duplicate endpoint and refetches the flows list', async () => {
    const json = (body: unknown, status = 200) =>
      new Response(JSON.stringify(body), {
        status,
        headers: { 'Content-Type': 'application/json' },
      });
    const flowRow = {
      id: 'flow-1',
      name: 'Support triage',
      flow_type: 'pipeline',
      definition: { flow_type: 'pipeline', nodes: [], connections: [] },
      published_version: 1,
      is_active: true,
      publish_status: 'idle',
      folder_id: null,
      tags: [],
      created_at: '2026-07-01T10:00:00',
      updated_at: '2026-07-01T10:00:00',
    };
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input).split('?')[0];
      if (path.endsWith('/api/flows/flow-1/duplicate') && init?.method === 'POST')
        return Promise.resolve(
          json({ ...flowRow, id: 'flow-2', name: 'Support triage (copy)' }, 201),
        );
      if (path.endsWith('/api/flows')) return Promise.resolve(json({ items: [flowRow] }));
      return Promise.resolve(json({ items: [] }));
    });
    vi.stubGlobal('fetch', fetchMock);

    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { FlowsPage } = await import('./FlowsPage');

    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={['/flows']}>
          <FlowsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    fireEvent.click(await screen.findByRole('button', { name: 'Duplicate' }));

    await waitFor(() => {
      const post = fetchMock.mock.calls.find(
        ([url, init]) =>
          String(url).endsWith('/api/flows/flow-1/duplicate') &&
          (init as RequestInit | undefined)?.method === 'POST',
      );
      expect(post).toBeTruthy();
    });
    // the success handler invalidates ['flows'] → the list is refetched
    await waitFor(() => {
      const listReads = fetchMock.mock.calls.filter(
        ([url, init]) =>
          String(url).split('?')[0].endsWith('/api/flows') &&
          (init as RequestInit | undefined)?.method !== 'POST',
      );
      expect(listReads.length).toBeGreaterThan(1);
    });
  });
});

function stubExportApi(exportResponse: () => Response) {
  const json = (body: unknown, status = 200) =>
    new Response(JSON.stringify(body), {
      status,
      headers: { 'Content-Type': 'application/json' },
    });
  const flowRow = {
    id: 'flow-1',
    name: 'Support triage',
    flow_type: 'pipeline',
    definition: { flow_type: 'pipeline', nodes: [], connections: [] },
    published_version: 1,
    is_active: true,
    publish_status: 'idle',
    folder_id: null,
    tags: [],
    created_at: '2026-07-01T10:00:00',
    updated_at: '2026-07-01T10:00:00',
  };
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
    const path = String(input).split('?')[0];
    if (path.endsWith('/api/flows/flow-1/export')) return Promise.resolve(exportResponse());
    if (path.endsWith('/api/flows')) return Promise.resolve(json({ items: [flowRow] }));
    return Promise.resolve(json({ items: [] }));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

describe('FlowsPage export', () => {
  it('downloads the template zip under the server-chosen filename', async () => {
    stubExportApi(
      () =>
        new Response('zipbytes', {
          status: 200,
          headers: {
            'Content-Type': 'application/zip',
            'Content-Disposition': 'attachment; filename="support-triage-template.zip"',
          },
        }),
    );
    // jsdom implements neither object URLs nor anchor-click navigation
    const objectUrls = URL as unknown as {
      createObjectURL?: (blob: Blob) => string;
      revokeObjectURL?: (url: string) => void;
    };
    objectUrls.createObjectURL = vi.fn(() => 'blob:mock');
    objectUrls.revokeObjectURL = vi.fn();
    const downloads: string[] = [];
    const click = vi
      .spyOn(HTMLAnchorElement.prototype, 'click')
      .mockImplementation(function (this: HTMLAnchorElement) {
        downloads.push(this.download);
      });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { FlowsPage } = await import('./FlowsPage');

    try {
      render(
        <QueryClientProvider client={client}>
          <MemoryRouter initialEntries={['/flows']}>
            <FlowsPage />
          </MemoryRouter>
        </QueryClientProvider>,
      );

      fireEvent.click(await screen.findByRole('button', { name: 'Export' }));

      await waitFor(() => expect(downloads).toEqual(['support-triage-template.zip']));
      expect(objectUrls.revokeObjectURL).toHaveBeenCalledWith('blob:mock');
      // the row action settles back from its pending state
      expect(await screen.findByRole('button', { name: 'Export' })).toBeEnabled();
    } finally {
      click.mockRestore();
      delete objectUrls.createObjectURL;
      delete objectUrls.revokeObjectURL;
    }
  });

  it('explains a secret-scan refusal in plain language', async () => {
    stubExportApi(
      () =>
        new Response(
          JSON.stringify({
            error: {
              code: 'secret_material_found',
              message: 'the package contains material that looks like secrets',
              detail: ['skills/escalation-basics.yaml'],
            },
          }),
          { status: 422, headers: { 'Content-Type': 'application/json' } },
        ),
    );
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { FlowsPage } = await import('./FlowsPage');

    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={['/flows']}>
          <FlowsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    fireEvent.click(await screen.findByRole('button', { name: 'Export' }));

    expect(
      await screen.findByText(
        /“Support triage” can't be exported — it contains text that looks like a secret/,
      ),
    ).toBeTruthy();
    expect(screen.getByText(/Found in: skills\/escalation-basics\.yaml/)).toBeTruthy();
  });
});
