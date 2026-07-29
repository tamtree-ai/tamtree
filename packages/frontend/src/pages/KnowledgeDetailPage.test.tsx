import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { KbDocument, KnowledgeBase } from '../lib/knowledge';
import { KnowledgeDetailPage } from './KnowledgeDetailPage';

const KB_ID = '01980000-0000-7000-8000-000000000001';

const kb = (overrides: Partial<KnowledgeBase>): KnowledgeBase => ({
  id: KB_ID,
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
  retriever_hybrid_alpha: null,
  distance_metric: 'cosine',
  vector_store: 'pgvector',
  document_count: 1,
  chunk_count: 4,
  created_at: '2026-07-08T10:00:00',
  updated_at: '2026-07-08T10:00:00',
  ...overrides,
});

const doc = (overrides: Partial<KbDocument>): KbDocument => ({
  id: '01980000-0000-7000-8000-0000000000aa',
  kb_id: KB_ID,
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
    if (init?.method === 'PATCH' && url.includes('/knowledge-bases/')) return json(kbs[0]);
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
      <MemoryRouter initialEntries={[`/knowledge/${KB_ID}`]}>
        <Routes>
          <Route path="/knowledge/:id" element={<KnowledgeDetailPage />} />
          <Route path="/knowledge" element={<div>Knowledge list</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('KnowledgeDetailPage', () => {
  it('shows documents with a plain-language status', async () => {
    stubApi([kb({})], [doc({ status: 'ingesting' })]);
    mount();
    expect(await screen.findByText('Processing')).toBeTruthy();
    expect(screen.getByText('https://example.com/policy.txt')).toBeTruthy();
  });

  it('shows a knowledge base’s storage with a friendly label', async () => {
    stubApi([kb({ vector_store: 'qdrant' })], []);
    mount();
    expect(await screen.findByText(/Storage: Qdrant/)).toBeTruthy();
  });

  it('adds a url document through the form', async () => {
    const fetchMock = stubApi([kb({ document_count: 0, chunk_count: 0 })], []);
    mount();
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
      // Untouched by this edit, and sent as what the KB already is: `null`
      // means unweighted, which is *not* the same claim as parking the slider
      // at 0.5, so an unrelated save must not quietly make that choice (BC1).
      retriever_hybrid_alpha: null,
      distance_metric: 'cosine',
    });
  });

  it('sends a balance the user actually moved', async () => {
    const fetchMock = stubApi([kb({})], []);
    mount();
    const slider = await screen.findByLabelText('Keywords to Meaning');
    // Radix drives the value from the keyboard as well as the pointer;
    // ArrowRight is the one interaction jsdom can carry out faithfully, having
    // no layout for a drag to happen in.
    fireEvent.keyDown(slider, { key: 'ArrowRight' });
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
    expect(body.retriever_hybrid_alpha).toBeGreaterThan(0.5);
  });

  it('offers the distance metric in plain language', async () => {
    stubApi([kb({})], []);
    mount();
    expect(await screen.findByLabelText('How closeness is measured')).toBeInTheDocument();
    // Plain-language UX: the label says what it does for the user, and the
    // metric's own jargon rides along in parentheses rather than leading.
    expect(screen.getByText('Meaning match (cosine) — recommended')).toBeInTheDocument();
  });

  it('renders the playground alongside the documents list', async () => {
    stubApi([kb({})], []);
    mount();
    expect(await screen.findByText('Test a question')).toBeInTheDocument();
    expect(screen.getByText('See exactly what agents would find.')).toBeInTheDocument();
  });

  it('shows a not-found message for a missing knowledge base', async () => {
    stubApi([], []);
    mount();
    expect(await screen.findByText(/doesn’t exist/)).toBeTruthy();
  });
});
