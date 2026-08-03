import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ToastProvider } from '../ui/toast';
import { NewKnowledgeBaseWizard, suggestName } from './NewKnowledgeBaseWizard';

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

function mount(onClose = vi.fn()) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <MemoryRouter initialEntries={['/knowledge']}>
          <NewKnowledgeBaseWizard onClose={onClose} />
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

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

describe('NewKnowledgeBaseWizard', () => {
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

  it('creates the base and enqueues the page in one go', async () => {
    const fetchMock = stubApi();
    mount();
    fireEvent.click(await screen.findByText('A web page'));
    fireEvent.change(screen.getByLabelText('Address'), {
      target: { value: 'https://docs.example.com/' },
    });
    fireEvent.click(screen.getByText('Create knowledge base'));

    expect((await postBody(fetchMock, '/knowledge-bases')).name).toBe('docs.example.com');
    const document = await postBody(fetchMock, '/documents');
    expect(document).toMatchObject({ source_kind: 'url', url: 'https://docs.example.com/' });
  });

  it('creates a base with no documents when there is nothing to enqueue yet', async () => {
    // A source configured on the detail page still gets a base made here.
    const fetchMock = stubApi();
    mount();
    fireEvent.click(await screen.findByText('Acme Tickets'));
    expect(screen.getByText(/set this source up on the knowledge base’s own page/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Tickets' } });
    fireEvent.click(screen.getByText('Create knowledge base'));

    await postBody(fetchMock, '/knowledge-bases');
    expect(
      fetchMock.mock.calls.some(
        ([u, init]) =>
          String(u).includes('/documents') && (init as RequestInit)?.method === 'POST',
      ),
    ).toBe(false);
  });

  it('posts pasted text as an upload document', async () => {
    const fetchMock = stubApi();
    mount();
    fireEvent.click(await screen.findByText('Paste text'));
    fireEvent.change(screen.getByLabelText('Content'), { target: { value: 'Refunds take 30 days.' } });
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Refund policy' } });
    fireEvent.click(screen.getByText('Create knowledge base'));

    expect(await postBody(fetchMock, '/documents')).toMatchObject({
      source_kind: 'upload',
      text: 'Refunds take 30 days.',
    });
  });

  it('keeps the settings step out of the way until it is asked for', async () => {
    stubApi();
    mount();
    fireEvent.click(await screen.findByText('Paste text'));
    expect(screen.queryByLabelText('Embedding model')).toBeNull();

    fireEvent.click(screen.getByText('How should it work?'));
    expect(await screen.findByLabelText('Embedding model')).toBeInTheDocument();
  });

  it('cannot create without a name', async () => {
    stubApi();
    mount();
    fireEvent.click(await screen.findByText('Paste text'));
    expect(screen.getByText('Create knowledge base').closest('button')).toBeDisabled();
  });

  it('lets you go back and pick something else', async () => {
    stubApi();
    mount();
    fireEvent.click(await screen.findByText('Paste text'));
    fireEvent.click(screen.getByText('Choose something else'));
    expect(await screen.findByText('What’s going in?')).toBeInTheDocument();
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

  it('closes when it is cancelled', async () => {
    const onClose = vi.fn();
    stubApi();
    mount(onClose);
    fireEvent.click(await screen.findByText('Cancel'));
    await waitFor(() => expect(onClose).toHaveBeenCalled());
  });
});
