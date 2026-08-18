/**
 * Ported from `NewKnowledgeBaseWizard.test.tsx` when the wizard became a page.
 * Every assertion about *what it does* is unchanged — the source tiles still
 * come from the inventory, the name is still suggested from the corpus, the
 * settings step is still out of the way until asked for. What changed is the
 * frame: Create is in the hero, and there is no Cancel because leaving is what
 * the back control is.
 */

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ToastProvider } from '../components/ui';
import { HeaderHarness } from '../test/header-harness';
import { KnowledgeNewPage, suggestName } from './KnowledgeNewPage';

/** Deliberately fictional. The tiles must come from the inventory, so a test
 *  naming a real connector would pass for the wrong reason. */
const SOURCES = [
  {
    name: 'url',
    family: 'knowledge_sources',
    tier: 'code',
    declared: true,
    plugin: null,
    enabled: true,
    capabilities: null,
    manifest: {
      name: 'url',
      display_name: 'A web page',
      description: 'Read one page and keep it up to date.',
      icon: null,
      tier: 'code',
      group_label: 'Built-in',
      badges: [],
      params: [],
      credentials: [],
      supports_probe: false,
      docs_url: null,
    },
  },
  {
    name: 'acme-tickets',
    family: 'knowledge_sources',
    tier: 'declarative',
    declared: true,
    plugin: null,
    enabled: true,
    capabilities: null,
    manifest: {
      name: 'acme-tickets',
      display_name: 'Acme Tickets',
      description: 'A source that exists only in this test.',
      icon: null,
      tier: 'declarative',
      group_label: 'Bring your own',
      badges: [],
      params: [],
      credentials: [],
      supports_probe: true,
      docs_url: null,
    },
  },
];

function stubApi(sources: unknown[] = SOURCES) {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const json = (payload: unknown, status = 200) =>
      Promise.resolve(
        new Response(JSON.stringify(payload), {
          status,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    if (url.includes('family=knowledge_sources')) return json({ items: sources });
    if (url.includes('family=vector_stores')) return json({ items: [] });
    if (url.includes('/api/vector-store-connections')) return json({ items: [] });
    if (url.includes('/api/models')) return json({ items: [] });
    if (init?.method === 'POST' && url.includes('/documents')) return json({ id: 'doc1' }, 201);
    if (init?.method === 'POST' && url.endsWith('/knowledge-bases'))
      return json({ id: 'kb-created', name: 'Support docs' }, 201);
    return json({ items: [] });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function LocationProbe() {
  return <span data-testid="location">{useLocation().pathname}</span>;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <MemoryRouter initialEntries={['/knowledge/new']}>
          <HeaderHarness>
            <LocationProbe />
            <Routes>
              <Route path="/knowledge/new" element={<KnowledgeNewPage />} />
              <Route path="/knowledge/:id" element={<p>Detail page</p>} />
            </Routes>
          </HeaderHarness>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

const createButton = () => screen.getByRole('button', { name: /Create knowledge base|Creating/ });

async function postBody(fetchMock: ReturnType<typeof stubApi>, suffix: string) {
  return await vi.waitFor(() => {
    const call = fetchMock.mock.calls.find(
      ([u, init]) => String(u).endsWith(suffix) && (init as RequestInit)?.method === 'POST',
    );
    if (!call) throw new Error(`no POST to ${suffix} yet`);
    return JSON.parse(String((call[1] as RequestInit).body));
  });
}

afterEach(() => vi.unstubAllGlobals());

describe('suggestName', () => {
  it('takes a host from a url, without the www', () => {
    expect(suggestName('url', 'https://www.docs.example.com/guide', [])).toBe('docs.example.com');
  });

  it('has nothing to suggest from a half-typed url', () => {
    expect(suggestName('url', 'https:/', [])).toBe('');
  });

  it('takes a file name without its extension', () => {
    const file = new File(['x'], 'Employee Handbook.pdf');
    expect(suggestName('upload', '', [{ file, status: 'pending' }])).toBe('Employee Handbook');
  });

  it('suggests nothing for a source it knows nothing about', () => {
    expect(suggestName('acme-tickets', '', [])).toBe('');
  });
});

describe('KnowledgeNewPage', () => {
  /* The page's own name is the only <h1>; the shell bar is a breadcrumb because
     `back` is set. */
  it('renders exactly one <h1>', () => {
    stubApi();
    mount();
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
  });

  it('asks what is going in before anything else', async () => {
    stubApi();
    mount();
    expect(await screen.findByText('What’s going in?')).toBeInTheDocument();
    // No name field yet: the corpus is what someone arrives with, not a name.
    expect(screen.queryByLabelText('Name')).toBeNull();
  });

  it('renders a tile per installed source, plus the two intrinsic ones', async () => {
    // The payoff: neither source below is named anywhere in `src/`, so
    // installing a connector adds a working tile with no frontend change.
    stubApi();
    mount();
    expect(await screen.findByText('Acme Tickets')).toBeInTheDocument();
    expect(screen.getByText('A web page')).toBeInTheDocument();
    expect(screen.getByText('Upload files')).toBeInTheDocument();
    expect(screen.getByText('Paste text')).toBeInTheDocument();
  });

  /* `upload` is a registered knowledge source as well as an intrinsic tile — it
     is what the ingest resolves a document's `content_ref` through — and it
     manifests as "File upload". Rendering the inventory verbatim put that tile
     beside the intrinsic "Upload files": two tiles for one thing, sharing a
     React key, of which only the intrinsic one opens the dropzone. */
  it('does not repeat an intrinsic tile that the inventory also declares', async () => {
    stubApi([
      ...SOURCES,
      {
        ...SOURCES[0],
        name: 'upload',
        manifest: {
          ...SOURCES[0].manifest,
          name: 'upload',
          display_name: 'File upload',
          description: 'Documents uploaded through the studio or the API.',
        },
      },
    ]);
    const warn = vi.spyOn(console, 'error').mockImplementation(() => {});
    mount();
    // Wait on an inventory-only tile: the intrinsic two render before the
    // query settles, so finding them proves nothing about what came back.
    expect(await screen.findByText('Acme Tickets')).toBeInTheDocument();
    expect(screen.queryByText('File upload')).toBeNull();

    // The duplicate key is why picking and coming back is the reproduction:
    // React drops one of a pair on first render and duplicates it on the next
    // reconciliation, so the tile appears twice on the way back.
    fireEvent.click(screen.getByText('A web page'));
    fireEvent.click(screen.getByRole('button', { name: 'Choose something else' }));
    expect(screen.getAllByText('Upload files')).toHaveLength(1);
    expect(warn.mock.calls.map(String).join(' ')).not.toMatch(/same key/);
    warn.mockRestore();
  });

  it('never advertises a source that is not installed', async () => {
    // The whole reason the hardcoded tile list was a correctness bug: on a
    // default install it offered connectors nothing could serve.
    stubApi([]);
    mount();
    expect(await screen.findByText('Upload files')).toBeInTheDocument();
    expect(screen.queryByText('A web page')).toBeNull();
    expect(screen.queryByText('Acme Tickets')).toBeNull();
  });

  it('still offers upload and paste when the inventory cannot be reached', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('nope', { status: 500 })));
    mount();
    expect(await screen.findByText('Upload files')).toBeInTheDocument();
    // The intrinsic tiles render immediately; the notice waits for the query to
    // settle, so it has to be awaited separately.
    expect(await screen.findByText(/Couldn’t load the installed sources/)).toBeInTheDocument();
  });

  it('prefills the name from the address, and stops once it is typed in', async () => {
    stubApi();
    mount();
    fireEvent.click(await screen.findByText('A web page'));
    fireEvent.change(screen.getByLabelText('Address'), {
      target: { value: 'https://docs.example.com/' },
    });
    expect((screen.getByLabelText('Name') as HTMLInputElement).value).toBe('docs.example.com');

    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'My docs' } });
    fireEvent.change(screen.getByLabelText('Address'), {
      target: { value: 'https://other.example.com/' },
    });
    // A name someone typed is never replaced by a later guess.
    expect((screen.getByLabelText('Name') as HTMLInputElement).value).toBe('My docs');
  });

  it('creates the base, enqueues the page, and lands on the detail page', async () => {
    const fetchMock = stubApi();
    mount();
    fireEvent.click(await screen.findByText('A web page'));
    fireEvent.change(screen.getByLabelText('Address'), {
      target: { value: 'https://docs.example.com/' },
    });
    fireEvent.click(createButton());

    expect((await postBody(fetchMock, '/knowledge-bases')).name).toBe('docs.example.com');
    const document = await postBody(fetchMock, '/documents');
    expect(document).toMatchObject({ source_kind: 'url', url: 'https://docs.example.com/' });

    expect(await screen.findByText('Detail page')).toBeInTheDocument();
    expect(screen.getByTestId('location').textContent).toBe('/knowledge/kb-created');
  });

  it('creates a base with no documents when there is nothing to enqueue yet', async () => {
    // A source configured on the detail page still gets a base made here.
    const fetchMock = stubApi();
    mount();
    fireEvent.click(await screen.findByText('Acme Tickets'));
    expect(screen.getByText(/set this source up on the knowledge base’s own page/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Tickets' } });
    fireEvent.click(createButton());

    await postBody(fetchMock, '/knowledge-bases');
    expect(
      fetchMock.mock.calls.some(
        ([u, init]) => String(u).includes('/documents') && (init as RequestInit)?.method === 'POST',
      ),
    ).toBe(false);
  });

  it('posts pasted text as an upload document', async () => {
    const fetchMock = stubApi();
    mount();
    fireEvent.click(await screen.findByText('Paste text'));
    fireEvent.change(screen.getByLabelText('Content'), {
      target: { value: 'Refunds take 30 days.' },
    });
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Refund policy' } });
    fireEvent.click(createButton());

    expect(await postBody(fetchMock, '/documents')).toMatchObject({
      source_kind: 'upload',
      text: 'Refunds take 30 days.',
    });
  });

  /* Advanced last and collapsed — a native <details>, so it is closed on
     arrival and its contents are still in the DOM for find-in-page. */
  it('keeps the settings step out of the way until it is asked for', async () => {
    stubApi();
    mount();
    fireEvent.click(await screen.findByText('Paste text'));
    expect(screen.getByText('How should it work?').closest('details')?.open).toBe(false);

    fireEvent.click(screen.getByText('How should it work?'));
    expect(screen.getByText('How should it work?').closest('details')?.open).toBe(true);
    expect(await screen.findByLabelText('Embedding model')).toBeInTheDocument();
  });

  it('cannot create without a name', async () => {
    stubApi();
    mount();
    fireEvent.click(await screen.findByText('Paste text'));
    expect(createButton()).toBeDisabled();
  });

  it('lets you go back and pick something else', async () => {
    stubApi();
    mount();
    fireEvent.click(await screen.findByText('Paste text'));
    fireEvent.click(screen.getByText('Choose something else'));
    expect(await screen.findByText('Upload files')).toBeInTheDocument();
    expect(screen.queryByLabelText('Name')).toBeNull();
  });

  it('says who can see the content', async () => {
    stubApi();
    mount();
    fireEvent.click(await screen.findByText('Paste text'));
    expect(
      screen.getByText('Only agents you attach it to can see this content.'),
    ).toBeInTheDocument();
  });

  it('offers only what the pipeline can actually parse', async () => {
    // P11.1: the copy this replaced advertised Word documents, which
    // `parse_blocks` has no parser for.
    stubApi();
    mount();
    fireEvent.click(await screen.findByText('Upload files'));
    const input = await screen.findByLabelText('Choose documents');
    expect(input.getAttribute('accept')).not.toContain('doc');
    expect(input.getAttribute('accept')).toContain('.pdf');
    expect(screen.getByText(/PDF, Markdown, text, HTML, JSON or CSV/)).toBeInTheDocument();
  });

  /* Leaving is the back control's job now — there is no Cancel, because the
     page is not a box that closes. */
  it('offers the hero back control instead of a Cancel', async () => {
    stubApi();
    mount();
    expect(screen.queryByRole('button', { name: 'Cancel' })).toBeNull();
    expect(
      screen.getByRole('link', { name: 'Back to Knowledge' }).getAttribute('href'),
    ).toBe('/knowledge');
  });

  /* IA10: what the form has already chosen is reported for real; what has not
     been measured is an empty state, not a zero. */
  it('renders the detail rail in its empty state', async () => {
    stubApi();
    mount();
    expect(
      await screen.findByText('Nothing indexed until the first document lands'),
    ).toBeInTheDocument();
    // The chosen model is already knowable, so it is reported for real — the
    // Advanced disclosure's Select names it too, hence `getAllByText`.
    expect(screen.getAllByText('Workspace default').length).toBeGreaterThan(0);
  });
});
