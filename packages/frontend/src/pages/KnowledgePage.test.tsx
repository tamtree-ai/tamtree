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
  retriever_mode: 'hybrid',
  retriever_top_k: 5,
  retriever_min_score: null,
  retriever_filters: {},
  vector_store: 'pgvector',
  document_count: 1,
  chunk_count: 4,
  created_at: '2026-07-08T10:00:00',
  updated_at: '2026-07-08T10:00:00',
  ...overrides,
});

const doc = (overrides: Partial<KbDocument>): KbDocument => ({
  id: '01980000-0000-7000-8000-0000000000aa',
  kb_id: '01980000-0000-7000-8000-000000000001',
  source_kind: 'url',
  uri: 'https://example.com/policy.txt',
  mime_type: 'text/plain',
  status: 'ready',
  error: '',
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

  it('shows documents with a plain-language status when a KB is selected', async () => {
    stubApi([kb({})], [doc({ status: 'ingesting' })]);
    mount();
    fireEvent.click(await screen.findByText('Handbook'));
    expect(await screen.findByText('Processing')).toBeTruthy();
    expect(screen.getByText('https://example.com/policy.txt')).toBeTruthy();
  });

  it('adds a url document through the form', async () => {
    const fetchMock = stubApi([kb({ document_count: 0, chunk_count: 0 })], []);
    mount();
    fireEvent.click(await screen.findByText('Handbook'));
    fireEvent.change(await screen.findByLabelText('Add from a link'), {
      target: { value: 'https://example.com/new.md' },
    });
    fireEvent.click(screen.getByText('Add document'));

    const post = await vi.waitFor(() => {
      const call = fetchMock.mock.calls.find(
        ([u, init]) =>
          String(u).endsWith('/documents') && (init as RequestInit)?.method === 'POST',
      );
      if (!call) throw new Error('no POST yet');
      return call;
    });
    const body = JSON.parse(String((post[1] as RequestInit).body));
    expect(body).toEqual({ source_kind: 'url', url: 'https://example.com/new.md' });
  });

  it('saves retrieval settings as a PATCH', async () => {
    const fetchMock = stubApi([kb({})], []);
    mount();
    fireEvent.click(await screen.findByText('Handbook'));
    fireEvent.change(await screen.findByLabelText('Results per search'), {
      target: { value: '9' },
    });
    fireEvent.change(screen.getByLabelText('Relevance floor'), { target: { value: '0.3' } });
    fireEvent.click(screen.getByText('Save settings'));

    const patch = await vi.waitFor(() => {
      const call = fetchMock.mock.calls.find(
        ([u, init]) =>
          String(u).includes('/knowledge-bases/') && (init as RequestInit)?.method === 'PATCH',
      );
      if (!call) throw new Error('no PATCH yet');
      return call;
    });
    const body = JSON.parse(String((patch[1] as RequestInit).body));
    expect(body).toEqual({
      retriever_mode: 'hybrid',
      retriever_top_k: 9,
      retriever_min_score: 0.3,
    });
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

  it('shows a knowledge base’s storage with a friendly label', async () => {
    stubApi([kb({ vector_store: 'qdrant' })], []);
    mount();
    fireEvent.click(await screen.findByText('Handbook'));
    expect(await screen.findByText(/Storage: Qdrant/)).toBeTruthy();
  });
});
