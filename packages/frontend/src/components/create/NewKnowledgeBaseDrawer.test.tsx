import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { KnowledgeBase } from '../../lib/knowledge';
import { NewKnowledgeBaseDrawer } from './NewKnowledgeBaseDrawer';

const kb = (overrides: Partial<KnowledgeBase>): KnowledgeBase => ({
  id: 'new-kb',
  name: 'Handbook',
  description: '',
  embed_profile: '',
  embed_dim: 1536,
  chunk_target_tokens: 400,
  chunk_overlap_pct: 10,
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
  // Both required on KnowledgeBase since knowledge-rag P1.1, which this branch
  // met on the merge: `null` alpha means unweighted (D-K1), and cosine is what
  // every KB has computed since 0013.
  retriever_hybrid_alpha: null,
  distance_metric: 'cosine',
  vector_store: 'pgvector',
  document_count: 0,
  chunk_count: 0,
  created_at: '2026-07-07T10:00:00',
  updated_at: '2026-07-07T10:00:00',
  ...overrides,
});

function stubApi() {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.includes('vector-stores')) {
      return Promise.resolve(
        new Response(JSON.stringify({ items: [{ name: 'pgvector' }] }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    if (init?.method === 'POST') {
      return Promise.resolve(
        new Response(JSON.stringify(kb({})), {
          status: 201,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const onCreated = vi.fn();
  const onClose = vi.fn();
  render(
    <QueryClientProvider client={client}>
      <NewKnowledgeBaseDrawer isOpen onClose={onClose} onCreated={onCreated} />
    </QueryClientProvider>,
  );
  return { onCreated, onClose };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('NewKnowledgeBaseDrawer', () => {
  it('creates a knowledge base and calls onCreated with it, without navigating', async () => {
    stubApi();
    const { onCreated } = mount();

    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Handbook' } });
    fireEvent.click(screen.getByRole('button', { name: 'Create' }));

    await vi.waitFor(() => expect(onCreated).toHaveBeenCalledTimes(1));
    expect(onCreated.mock.calls[0][0]).toMatchObject({ id: 'new-kb', name: 'Handbook' });
  });

  it('disables Create until a name is entered', () => {
    stubApi();
    mount();
    expect(screen.getByRole('button', { name: 'Create' })).toBeDisabled();
  });
});
