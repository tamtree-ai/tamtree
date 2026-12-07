import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { DocumentDrawer } from './DocumentDrawer';

const KB = 'kb-1';
const DOC = 'doc-1';

const detail = (overrides: Record<string, unknown> = {}) => ({
  id: DOC,
  kb_id: KB,
  source_kind: 'upload',
  uri: 'handbook.md',
  title: 'Handbook',
  tags: [],
  mime_type: 'text/markdown',
  status: 'ready',
  error: '',
  chunk_count: 5,
  ingest_stage: '',
  warning: '',
  parent_document_id: null,
  source_version: null,
  run_id: null,
  created_at: '2026-12-07T09:00:00Z',
  updated_at: '2026-12-07T09:00:00Z',
  progress: { started_at: null, pieces_done: null, pieces_total: null, finished_at: null },
  source: { filename: 'handbook.md', mime_type: 'text/markdown' },
  metadata_keys: ['headings_path', 'page'],
  ...overrides,
});

const passage = (ord: number) => ({
  id: `c${ord}`,
  ord,
  text: `Passage ${ord}`,
  metadata: { headings_path: ['Handbook', 'Leave'], page: ord + 1 },
});

function stub({
  doc = detail(),
  pages = [[passage(0), passage(1)], [passage(2)]],
  unavailable = false,
}: {
  doc?: Record<string, unknown>;
  pages?: ReturnType<typeof passage>[][];
  unavailable?: boolean;
} = {}) {
  const json = (body: unknown, status = 200) =>
    Promise.resolve(
      new Response(JSON.stringify(body), {
        status,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
    const url = new URL(String(input), 'http://test');
    if (url.pathname.endsWith('/chunks')) {
      if (unavailable) {
        return json(
          {
            error: {
              code: 'chunks_unavailable',
              message: 'This knowledge base’s vector store cannot read its passages back.',
            },
          },
          409,
        );
      }
      const index = Number(url.searchParams.get('offset') ?? 0) / 2;
      const page = pages[index] ?? [];
      return json({ items: page, next_offset: index + 1 < pages.length ? (index + 1) * 2 : null });
    }
    return json(doc);
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount(props: Partial<Parameters<typeof DocumentDrawer>[0]> = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <DocumentDrawer kbId={KB} documentId={DOC} onClose={() => {}} {...props} />
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('DocumentDrawer (knowledge indexing 4.3)', () => {
  it('shows what was read and what was indexed, in order', async () => {
    stub();
    mount();
    expect(await screen.findByTestId('document-drawer')).toHaveTextContent('handbook.md');
    expect(await screen.findByText('Passage 0')).toBeInTheDocument();
    expect(screen.getAllByText('Handbook › Leave')).toHaveLength(2);
    expect(screen.getByText('page 1')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Show more passages' }));
    expect(await screen.findByText('Passage 2')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Show more passages' })).toBeNull();
  });

  it('puts the fix next to a failure', async () => {
    stub({ doc: detail({ status: 'error', error: 'Embedding model changed.' }) });
    const onReingest = vi.fn();
    mount({ onReingest });
    expect(await screen.findByText('Embedding model changed.')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Re-ingest' }));
    expect(onReingest).toHaveBeenCalledWith(DOC);
  });

  it('says when the store cannot read passages back', async () => {
    stub({ unavailable: true });
    mount();
    expect(
      await screen.findByText('This knowledge base’s vector store cannot read its passages back.'),
    ).toBeInTheDocument();
  });

  it('pages until it finds the passage a search result opened', async () => {
    const fetchMock = stub();
    mount({ focusChunkId: 'c2' });
    const focused = await screen.findByText('Passage 2');
    expect(focused.closest('li')).toHaveAttribute('data-focused', 'true');
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.filter(([u]) => String(u).includes('/chunks')).length,
      ).toBe(2),
    );
  });
});
