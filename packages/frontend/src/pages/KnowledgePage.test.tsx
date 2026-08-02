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

  it('offers the available storage options with plain-language names', async () => {
    stubApi([], []);
    mount();
    fireEvent.click(await screen.findByText('New knowledge base'));
    expect(await screen.findByRole('option', { name: 'Built-in (pgvector)' })).toBeTruthy();
    expect(screen.getByRole('option', { name: 'Qdrant' })).toBeTruthy();
  });

  it('defaults the storage choice to pgvector', async () => {
    stubApi([], []);
    mount();
    fireEvent.click(await screen.findByText('New knowledge base'));
    await screen.findByRole('option', { name: 'Built-in (pgvector)' });
    const select = screen.getByLabelText('Storage') as HTMLSelectElement;
    expect(select.value).toBe('pgvector');
  });

  it('sends the selected vector store when creating a knowledge base', async () => {
    const fetchMock = stubApi([kb({})], []);
    mount();
    fireEvent.click(await screen.findByText('New knowledge base'));
    await screen.findByRole('option', { name: 'Qdrant' });
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Support docs' } });
    fireEvent.change(screen.getByLabelText('Storage'), { target: { value: 'qdrant' } });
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
    expect(body).toEqual({
      name: 'Support docs',
      description: '',
      embed_profile: '',
      vector_store: 'qdrant',
    });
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
