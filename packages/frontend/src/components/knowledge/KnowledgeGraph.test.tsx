import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { GraphEntityDetail, KnowledgeBase, KnowledgeGraphData } from '../../lib/knowledge';
import { KnowledgeGraph } from './KnowledgeGraph';

const KB_ID = '01980000-0000-7000-8000-000000000001';

/** Only the fields this component reads. The explorer takes the whole
 *  `KnowledgeBase` because that is what the page has, but it uses the id — so a
 *  full fixture here would be twenty fields of noise. */
const kb = (overrides: Partial<KnowledgeBase> = {}): KnowledgeBase =>
  ({
    id: KB_ID,
    name: 'Handbook',
    graph_enabled: true,
    graph_profile: '',
    graph_entity_count: 3,
    ...overrides,
  }) as KnowledgeBase;

const ACME = { id: 'e1', name: 'Acme', type: 'org', description: 'the supplier', chunk_count: 5 };
const WIDGET = { id: 'e2', name: 'Widget', type: 'product', description: '', chunk_count: 2 };
const ADA = { id: 'e3', name: 'Ada', type: 'person', description: '', chunk_count: 1 };

const graph = (overrides: Partial<KnowledgeGraphData> = {}): KnowledgeGraphData => ({
  entities: [ACME, WIDGET, ADA],
  relations: [{ source: 'e1', target: 'e2', label: 'makes' }],
  total_entities: 3,
  ...overrides,
});

const detail = (overrides: Partial<GraphEntityDetail> = {}): GraphEntityDetail => ({
  entity: ACME,
  related: ['Widget'],
  chunks: [
    {
      chunk_id: 'c1',
      document_id: 'd1',
      document_title: 'supplier-notes.md',
      text: 'Acme ships every Tuesday.',
    },
  ],
  ...overrides,
});

function stubApi(data: KnowledgeGraphData = graph(), entity: GraphEntityDetail = detail()) {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
    const url = String(input);
    const json = (payload: unknown) =>
      Promise.resolve(
        new Response(JSON.stringify(payload), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    if (url.includes('/graph/entities/')) return json(entity);
    if (url.includes('/graph')) return json(data);
    return json({ items: [] });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount(base: KnowledgeBase = kb(), onAsk?: (query: string) => void) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <KnowledgeGraph kb={base} onAsk={onAsk} />
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('KnowledgeGraph', () => {
  it('names every topic in text, never by colour alone', async () => {
    // The label *is* the identity here — see the module note on why type is a
    // filter rather than six hues on an all-pairs canvas.
    stubApi();
    mount();
    expect(await screen.findByText('Acme')).toBeInTheDocument();
    expect(screen.getByText('Widget')).toBeInTheDocument();
    expect(screen.getByText('Ada')).toBeInTheDocument();
  });

  it('says what it is not showing when the cap bit', async () => {
    // Presenting a slice as the whole is the difference between a summary and
    // a wrong answer.
    stubApi(graph({ total_entities: 4120 }));
    mount();
    expect(
      await screen.findByText(/Showing the 3 most connected topics of 4120/),
    ).toBeInTheDocument();
  });

  it('counts plainly when nothing was cut', async () => {
    stubApi();
    mount();
    expect(await screen.findByText(/^3 topics\./)).toBeInTheDocument();
  });

  it('offers only the types this graph actually has', async () => {
    // A chip that would empty the canvas is a dead control.
    stubApi();
    mount();
    expect(await screen.findByRole('button', { name: 'Organisations' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'People' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Places' })).toBeNull();
  });

  it('filters to a type without touching how anything is drawn', async () => {
    stubApi();
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'People' }));
    await waitFor(() => expect(screen.queryByText('Acme')).toBeNull());
    expect(screen.getByText('Ada')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'People' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
  });

  it('finds a topic by name and opens it', async () => {
    // Finding "Acme" among hundreds of dots by eye is not something anyone does
    // twice, which is the whole reason the search box earns its place.
    stubApi();
    mount();
    fireEvent.change(await screen.findByLabelText('Find a topic'), {
      target: { value: 'wid' },
    });
    fireEvent.click(await screen.findByRole('button', { name: /Widget/ }));
    expect(await screen.findByRole('button', { name: 'Close topic' })).toBeInTheDocument();
  });

  it('shows what a topic connects to and where it appears', async () => {
    stubApi();
    mount();
    fireEvent.change(await screen.findByLabelText('Find a topic'), {
      target: { value: 'acme' },
    });
    fireEvent.click(await screen.findByRole('button', { name: /Acme/ }));

    expect(await screen.findByText('the supplier')).toBeInTheDocument();
    expect(screen.getByText('Connected to')).toBeInTheDocument();
    expect(screen.getByText('supplier-notes.md')).toBeInTheDocument();
    expect(screen.getByText('Acme ships every Tuesday.')).toBeInTheDocument();
    // The type is spelled out rather than encoded — no raw enum reaches a user.
    expect(screen.getByText(/Organisations · mentioned in 5 pieces/)).toBeInTheDocument();
  });

  it('hands an entity name back to the playground', async () => {
    const onAsk = vi.fn();
    stubApi();
    mount(kb(), onAsk);
    fireEvent.change(await screen.findByLabelText('Find a topic'), {
      target: { value: 'acme' },
    });
    fireEvent.click(await screen.findByRole('button', { name: /Acme/ }));
    fireEvent.click(await screen.findByRole('button', { name: 'Search for this' }));
    expect(onAsk).toHaveBeenCalledWith('Acme');
  });

  it('says how to build the graph when there is nothing in it', async () => {
    // The state a knowledge base sits in between switching the setting on and
    // re-indexing — which the settings card also warns about, and which would
    // otherwise render as an empty canvas that looks broken.
    stubApi(graph({ entities: [], relations: [], total_entities: 0 }));
    mount();
    expect(await screen.findByText(/Re-index this knowledge base/)).toBeInTheDocument();
  });
});
