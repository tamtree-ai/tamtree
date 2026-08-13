import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { Asset } from '../lib/assets';
import { AssetsPage } from './AssetsPage';

const asset = (overrides: Partial<Asset>): Asset => ({
  id: '01980000-0000-7000-8000-000000000001',
  name: 'logo.png',
  kind: 'logo',
  mime_type: 'image/png',
  size_bytes: 4096,
  metadata: { tags: ['brand'] },
  source: 'uploaded',
  created_by_run_id: null,
  content_hash: 'abc',
  created_at: '2026-07-08T10:00:00',
  updated_at: '2026-07-08T10:00:00',
  ...overrides,
});

function stubApi(assets: Asset[], role = 'editor') {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    const json = (payload: unknown, status = 200) =>
      Promise.resolve(
        new Response(JSON.stringify(payload), {
          status,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    if (url.endsWith('/api/auth/me')) {
      return json({
        id: 'u1',
        email: 'e@x.io',
        name: 'Ed',
        workspace_id: 'w1',
        workspace_name: 'Acme',
        role,
      });
    }
    if (url.includes('/api/assets') && method === 'POST') return json(assets[0] ?? asset({}), 201);
    if (url.includes('/api/assets') && method === 'PATCH')
      return json(asset({ name: 'renamed.png' }));
    if (url.includes('/api/assets') && method === 'DELETE')
      return Promise.resolve(new Response(null, { status: 204 }));
    if (url.includes('/api/assets')) return json({ items: assets });
    return json({ items: assets });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/assets']}>
        <AssetsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('AssetsPage', () => {
  /* The header flip, at runtime. The source rule in `page-conformance.test.ts`
     says this page renders its own `PageHeader` and never calls `usePageHeader`;
     this says what that buys — the shell bar is left showing a breadcrumb, so
     there is exactly one `<h1>` on screen rather than two saying the same thing. */
  it('renders exactly one <h1> — the shell bar keeps its breadcrumb', async () => {
    stubApi([asset({})]);
    mount();
    await screen.findByText('logo.png');
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
  });


  it('lists assets with kind and size', async () => {
    stubApi([asset({}), asset({ id: 'a2', name: 'song.mp3', kind: 'audio', mime_type: 'audio/mpeg', size_bytes: 2_000_000 })]);
    mount();
    expect(await screen.findByText('logo.png')).toBeTruthy();
    expect(screen.getByText('song.mp3')).toBeTruthy();
    expect(screen.getByText(/Logo · 4\.0 KB/)).toBeTruthy();
  });

  it('shows the empty state when nothing is stored', async () => {
    stubApi([]);
    mount();
    expect(await screen.findByText('No assets yet.')).toBeTruthy();
    expect(screen.getByText('Upload your first file')).toBeTruthy();
  });

  it('hides upload and delete affordances for a viewer', async () => {
    stubApi([asset({})], 'viewer');
    mount();
    await screen.findByText('logo.png');
    expect(screen.queryByText('Upload files')).toBeNull();
    fireEvent.click(screen.getByText('logo.png'));
    expect(await screen.findByText('Download')).toBeTruthy();
    expect(screen.queryByText('Delete asset')).toBeNull();
    expect(screen.queryByLabelText('Name')).toBeNull();
  });

  it('offers upload for an editor', async () => {
    stubApi([asset({})], 'editor');
    mount();
    expect(await screen.findByText('Upload files')).toBeTruthy();
  });

  it('sends the kind filter as a query param', async () => {
    const fetchMock = stubApi([asset({})]);
    mount();
    await screen.findByText('logo.png');
    // Kind is behind the Filters disclosure now — five filters across the full
    // width of the page, four of them usually untouched, is what it is for.
    fireEvent.click(screen.getByRole('button', { name: /Filters/ }));
    fireEvent.change(screen.getByLabelText('Kind'), { target: { value: 'audio' } });

    const call = await vi.waitFor(() => {
      const hit = fetchMock.mock.calls.find(([u]) => String(u).includes('kind=audio'));
      if (!hit) throw new Error('no filtered request yet');
      return hit;
    });
    expect(String(call[0])).toContain('kind=audio');
  });

  it('opens the detail panel with a provenance link for generated assets', async () => {
    stubApi([asset({ source: 'generated', created_by_run_id: 'run-123' })]);
    mount();
    fireEvent.click(await screen.findByText('logo.png'));
    const link = await screen.findByText('Generated by a run →');
    expect(link.getAttribute('href')).toBe('/runs/run-123');
  });

  it('switches to the table view', async () => {
    stubApi([asset({})]);
    mount();
    await screen.findByText('logo.png');
    // The shared `ViewToggle` renders radios, not buttons, and the values are
    // the same cards/table pair every other listing uses.
    fireEvent.click(screen.getByRole('radio', { name: /Table/ }));
    expect(screen.getByRole('table')).toBeTruthy();
    expect(within(screen.getByRole('table')).getByText('Uploaded')).toBeTruthy();
  });

  it('confirms before deleting', async () => {
    const fetchMock = stubApi([asset({})]);
    mount();
    fireEvent.click(await screen.findByText('logo.png'));
    fireEvent.click(await screen.findByText('Delete asset'));
    expect(screen.getByText('Delete permanently?')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Delete' }));

    await vi.waitFor(() => {
      const hit = fetchMock.mock.calls.find(
        ([u, init]) =>
          String(u).includes('/api/assets/') && (init as RequestInit)?.method === 'DELETE',
      );
      if (!hit) throw new Error('no DELETE yet');
    });
  });

  it('uploads a chosen file as multipart form data', async () => {
    const fetchMock = stubApi([asset({})]);
    mount();
    fireEvent.click(await screen.findByText('Upload files'));
    const file = new File(['hello'], 'note.txt', { type: 'text/plain' });
    fireEvent.change(screen.getByLabelText('Choose files to upload'), {
      target: { files: [file] },
    });
    fireEvent.click(screen.getByRole('button', { name: /Upload 1/ }));

    const post = await vi.waitFor(() => {
      const hit = fetchMock.mock.calls.find(
        ([u, init]) =>
          String(u).endsWith('/api/assets') && (init as RequestInit)?.method === 'POST',
      );
      if (!hit) throw new Error('no POST yet');
      return hit;
    });
    expect((post[1] as RequestInit).body instanceof FormData).toBe(true);
  });
});
