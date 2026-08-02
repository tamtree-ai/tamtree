import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { KbDocument, KnowledgeBase, VectorStoreOption } from '../lib/knowledge';
import { KnowledgePage } from './KnowledgePage';

const kb = (overrides: Partial<KnowledgeBase>): KnowledgeBase => ({
  id: '01980000-0000-7000-8000-000000000001',
  name: 'Handbook',
  description: 'HR docs',
  embed_profile: 'fake',
  embed_dim: 8,
  chunk_target_tokens: 800,
  chunk_overlap_pct: 15,
  chunk_strategy: 'auto',
  retriever_neighbor_radius: 0,
  rerank_profile: '',
  rerank_top_n: null,
  embed_model: '',
  active_document_count: 0,
  error_document_count: 0,
  prep: {},
  vector_store_connection_id: null,
  graph_enabled: false,
  graph_profile: '',
  graph_entity_count: 0,
  sync_frequency: 'manual',
  last_synced_at: null,
  retriever_mode: 'hybrid',
  retriever_top_k: 5,
  retriever_min_score: null,
  retriever_filters: {},
  retriever_hybrid_alpha: null,
  distance_metric: 'cosine',
  vector_store: 'pgvector',
  document_count: 1,
  chunk_count: 4,
  created_at: '2026-07-08T10:00:00',
  updated_at: '2026-07-08T10:00:00',
  ...overrides,
});

const VECTOR_STORES: VectorStoreOption[] = [
  { name: 'pgvector', native_hybrid: true, native_keyword: true },
  { name: 'qdrant', native_hybrid: false, native_keyword: false },
];

function stubApi(kbs: KnowledgeBase[], docs: KbDocument[]) {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const json = (payload: unknown, status = 200) =>
      Promise.resolve(
        new Response(JSON.stringify(payload), {
          status,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    if (init?.method === 'POST' && url.endsWith('/documents')) return json(docs[0], 201);
    if (url.includes('/documents')) return json({ items: docs });
    // P5.1's embedding picker asks for these; answering them keeps the stub
    // honest about which requests the page actually makes.
    if (url.includes('/api/models')) return json({ items: [] });
    // P8.2: the storage picker renders from this and from nothing else. The
    // second store is deliberately fictional — a test naming a real vendor
    // would pass for the wrong reason the day someone special-cased it.
    if (url.includes('family=vector_stores'))
      return json({
        items: [
          {
            name: 'pgvector',
            family: 'vector_stores',
            tier: 'code',
            declared: true,
            plugin: null,
            enabled: true,
            capabilities: { native_hybrid: true, native_keyword: true },
            manifest: {
              name: 'pgvector',
              display_name: 'Built-in storage',
              description: 'Stored in this app’s own database.',
              icon: null,
              tier: 'code',
              group_label: 'Built-in',
              badges: ['in your database'],
              params: [],
              credentials: [],
              supports_probe: false,
              docs_url: null,
            },
          },
          {
            name: 'novel-store',
            family: 'vector_stores',
            tier: 'code',
            declared: true,
            plugin: 'tamtree-vectorstore-novel',
            enabled: true,
            capabilities: { native_hybrid: false, native_keyword: false },
            manifest: {
              name: 'novel-store',
              display_name: 'Novel Store',
              description: 'A store that exists only in this test.',
              icon: null,
              tier: 'code',
              group_label: 'Bring your own',
              badges: [],
              params: [
                {
                  name: 'endpoint',
                  label: 'Endpoint',
                  type: 'string',
                  required: true,
                },
              ],
              credentials: [],
              supports_probe: false,
              docs_url: null,
            },
          },
        ],
      });
    if (url.includes('/api/vector-store-connections')) return json({ items: [] });
    if (url.includes('/api/extensions')) return json({ items: [] });
    if (url.endsWith('/vector-stores')) return json({ items: VECTOR_STORES });
    if (init?.method === 'POST' && url.endsWith('/knowledge-bases')) return json(kbs[0], 201);
    if (url.endsWith('/knowledge-bases')) return json({ items: kbs });
    return json({ items: kbs });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/knowledge']}>
        <KnowledgePage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('KnowledgePage', () => {
  it('lists knowledge bases with document/chunk counts', async () => {
    stubApi([kb({}), kb({ id: 'kb2', name: 'FAQ', document_count: 0, chunk_count: 0 })], []);
    mount();
    expect(await screen.findByText('Handbook')).toBeTruthy();
    expect(screen.getByText('FAQ')).toBeTruthy();
  });

  it('shows the empty state before any knowledge base exists', async () => {
    stubApi([], []);
    mount();
    expect(await screen.findByText('No knowledge bases yet.')).toBeTruthy();
    expect(screen.getByText('Create your first knowledge base')).toBeTruthy();
  });

  it('links each knowledge base to its detail page', async () => {
    stubApi([kb({})], []);
    mount();
    const link = await screen.findByText('Handbook');
    expect(link.closest('a')?.getAttribute('href')).toBe(
      '/knowledge/01980000-0000-7000-8000-000000000001',
    );
  });

  it('builds the storage sections from each manifest’s own group label', async () => {
    // P8.2 (D-K12): the payoff test. Neither store below is named anywhere in
    // `src/` — the sections, the labels and the badges all come from the
    // inventory, so installing an adapter adds a working option with no
    // frontend change.
    stubApi([], []);
    mount();
    fireEvent.click(await screen.findByText('New knowledge base'));

    expect(await screen.findByText('Built-in')).toBeTruthy();
    expect(screen.getByText('Bring your own')).toBeTruthy();
    expect(screen.getByText('Built-in storage')).toBeTruthy();
    expect(screen.getByText('Novel Store')).toBeTruthy();
  });

  it('derives capability badges from what each store declares', async () => {
    stubApi([], []);
    mount();
    fireEvent.click(await screen.findByText('New knowledge base'));
    await screen.findByText('Novel Store');

    // Phrased as what the user gets, not as the flag's name — and the
    // meaning-only badge is what tells someone their hybrid search will not
    // be hybrid there.
    expect(screen.getByText('meaning + keywords')).toBeTruthy();
    expect(screen.getByText('meaning-only search')).toBeTruthy();
    expect(screen.getByText('in your database')).toBeTruthy();
  });

  it('defaults to the built-in store', async () => {
    stubApi([], []);
    mount();
    fireEvent.click(await screen.findByText('New knowledge base'));
    const builtIn = (await screen.findByText('Built-in storage')).closest('button');
    expect(builtIn?.getAttribute('aria-pressed')).toBe('true');
  });

  it('sends the chosen store when creating a knowledge base', async () => {
    const fetchMock = stubApi([kb({})], []);
    mount();
    fireEvent.click(await screen.findByText('New knowledge base'));
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Support docs' } });
    fireEvent.click((await screen.findByText('Novel Store')).closest('button')!);
    fireEvent.click(screen.getByText('Create'));

    const post = await vi.waitFor(() => {
      const call = fetchMock.mock.calls.find(
        ([u, init]) =>
          String(u).endsWith('/knowledge-bases') && (init as RequestInit)?.method === 'POST',
      );
      if (!call) throw new Error('no POST yet');
      return call;
    });
    const body = JSON.parse(String((post[1] as RequestInit).body));
    expect(body.vector_store).toBe('novel-store');
    expect(body.vector_store_connection_id).toBeNull();
  });

  // -- P6.3: activity on the card ---------------------------------------------

  it('shows a card as updating while any of its documents is running', async () => {
    stubApi([kb({ active_document_count: 2 })], []);
    mount();
    expect(await screen.findByText('Updating')).toBeTruthy();
  });

  it('flags a card whose documents failed', async () => {
    stubApi([kb({ error_document_count: 3 })], []);
    mount();
    expect(await screen.findByText('3 needs attention')).toBeTruthy();
  });

  it('lets activity win over a past failure', async () => {
    // A KB that is both working and holding an old failure is best described by
    // what it is doing now — the failure is still there to see once it settles.
    stubApi([kb({ active_document_count: 1, error_document_count: 1 })], []);
    mount();
    expect(await screen.findByText('Updating')).toBeTruthy();
    expect(screen.queryByText('1 needs attention')).toBeNull();
  });

  it('says nothing on a settled knowledge base', async () => {
    stubApi([kb({})], []);
    mount();
    await screen.findByText('Handbook');
    expect(screen.queryByText('Updating')).toBeNull();
    expect(screen.queryByText(/needs attention/)).toBeNull();
  });
});
