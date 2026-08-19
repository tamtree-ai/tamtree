/**
 * What the listing still owes, now that uploading and inspecting are pages.
 *
 * The upload test moved to `AssetNewPage.test.tsx` and everything the side
 * panel did — provenance, Download, the name/tags form, Delete — is
 * `AssetDetailPage.test.tsx`. What is left is the collection, its filters, and
 * the two ways into a record.
 */

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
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

function LocationProbe() {
  return <span data-testid="location">{useLocation().pathname}</span>;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/assets']}>
        <LocationProbe />
        <Routes>
          <Route path="/assets" element={<AssetsPage />} />
          <Route path="/assets/new" element={<p>Upload page</p>} />
          <Route path="/assets/:id" element={<p>Detail page</p>} />
        </Routes>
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

  it('offers a viewer no way to upload', async () => {
    // §P9.3 — the UI never offers an action the authz matrix would reject. What
    // a viewer sees *on the record* is `AssetDetailPage.test.tsx`.
    stubApi([asset({})], 'viewer');
    mount();
    await screen.findByText('logo.png');
    expect(screen.queryByText('Upload files')).toBeNull();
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

  /* A card is a link now, not a button that reveals a panel — so the asset it
     opens can be middle-clicked, bookmarked and sent to someone. */
  it('opens an asset from its card', async () => {
    stubApi([asset({})]);
    mount();
    fireEvent.click(await screen.findByRole('link', { name: /logo\.png/ }));
    expect(await screen.findByText('Detail page')).toBeTruthy();
    expect(screen.getByTestId('location').textContent).toBe(
      '/assets/01980000-0000-7000-8000-000000000001',
    );
  });

  it('opens an asset from its row in the table view', async () => {
    stubApi([asset({})]);
    mount();
    await screen.findByText('logo.png');
    fireEvent.click(screen.getByRole('radio', { name: /Table/ }));
    fireEvent.click(within(screen.getByRole('table')).getByRole('link', { name: 'logo.png' }));
    expect(await screen.findByText('Detail page')).toBeTruthy();
  });

  it('sends the primary to the upload page rather than unfolding a drop target', async () => {
    stubApi([asset({})]);
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Upload files' }));
    expect(await screen.findByText('Upload page')).toBeTruthy();
    expect(screen.getByTestId('location').textContent).toBe('/assets/new');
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

});
