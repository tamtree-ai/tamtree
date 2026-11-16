import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { parseQuery, snippetParts, type RecentHit, type SearchResults } from '../lib/search';
import { GlobalSearch } from './GlobalSearch';

const FLOW_ID = '01980000-0000-7000-8000-0000000000f1';

const RESULTS: SearchResults = {
  took_ms: 3,
  groups: [
    {
      kind: 'flow',
      label: 'Workflows',
      total: 7,
      items: [
        {
          kind: 'flow',
          id: FLOW_ID,
          title: 'Invoice triage',
          subtitle: 'Finance › Inbox',
          snippet_html: 'Sends &lt;b&gt; <mark>invoices</mark> on',
          url: `/flows/${FLOW_ID}/edit`,
          meta: { live: true },
          score: 3,
        },
      ],
    },
  ],
};

const RECENT: RecentHit[] = [
  {
    kind: 'agent',
    id: 'a1',
    title: 'AP clerk',
    subtitle: null,
    url: '/agents/a1',
    meta: {},
    opened_at: new Date().toISOString(),
  },
];

function Where() {
  const location = useLocation();
  return <output data-testid="where">{location.pathname + location.search}</output>;
}

function setup() {
  const calls: { url: string; method: string; body?: string }[] = [];
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    calls.push({ url, method: init?.method ?? 'GET', body: init?.body as string | undefined });
    let body: unknown = {};
    if (url.startsWith('/api/search/recent') && (init?.method ?? 'GET') === 'GET') body = { items: RECENT };
    else if (url.startsWith('/api/search/recent')) return Promise.resolve(new Response(null, { status: 204 }));
    else if (url.startsWith('/api/search?')) body = RESULTS;
    return Promise.resolve(new Response(JSON.stringify(body), { status: 200 }));
  });
  vi.stubGlobal('fetch', fetchMock);
  const onClose = vi.fn();
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={['/dashboard']}>
        <Routes>
          <Route
            path="*"
            element={
              <>
                <GlobalSearch open onClose={onClose} permissions={['read:workspace']} />
                <Where />
              </>
            }
          />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return { calls, onClose };
}

function type(value: string) {
  fireEvent.change(screen.getByRole('searchbox', { name: 'Search everything' }), {
    target: { value },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe('GlobalSearch', () => {
  it('shows recents and quick actions before typing', async () => {
    setup();
    expect(await screen.findByText('AP clerk')).toBeInTheDocument();
    expect(screen.getByText('Recent')).toBeInTheDocument();
    expect(screen.getByText('New workflow')).toBeInTheDocument();
  });

  it('searches after typing and shows grouped hits with the snippet as text and marks', async () => {
    const { calls } = setup();
    type('invoice');
    expect(await screen.findByText('Invoice triage')).toBeInTheDocument();
    expect(calls.some((c) => c.url === '/api/search?q=invoice')).toBe(true);
    expect(screen.getByText('1 of 7')).toBeInTheDocument();
    expect(screen.getByText('Live')).toBeInTheDocument();
    const mark = screen.getByText('invoices');
    expect(mark.tagName).toBe('MARK');
    // The escaped `<b>` stays text: no element was made from it.
    expect(screen.getByText(/Sends <b>/)).toBeInTheDocument();
    expect(document.querySelector('b')).toBeNull();
  });

  it('opens a hit with Enter, records the open and closes', async () => {
    const { calls, onClose } = setup();
    type('invoice');
    await screen.findByText('Invoice triage');
    fireEvent.keyDown(screen.getByRole('dialog'), { key: 'Enter' });
    expect(screen.getByTestId('where').textContent).toBe(`/flows/${FLOW_ID}/edit`);
    expect(onClose).toHaveBeenCalled();
    await waitFor(() =>
      expect(calls.find((c) => c.method === 'POST')?.body).toBe(
        JSON.stringify({ kind: 'flow', id: FLOW_ID }),
      ),
    );
  });

  it('matches rail pages locally and opens them', async () => {
    setup();
    type('runs');
    const page = await screen.findByRole('button', { name: /^Runs\s*Page$/ });
    fireEvent.click(page);
    expect(screen.getByTestId('where').textContent).toBe('/runs');
  });

  it('a typed kind prefix becomes the chip and narrows the request', async () => {
    const { calls } = setup();
    type('agent: clerk');
    await waitFor(() =>
      expect(calls.some((c) => c.url === '/api/search?q=clerk&kinds=agent')).toBe(true),
    );
    expect(screen.getByRole('tab', { name: 'Agents' })).toHaveAttribute('aria-selected', 'true');
  });

  it('Tab cycles the kind chips', async () => {
    setup();
    await screen.findByText('AP clerk');
    const dialog = screen.getByRole('dialog');
    act(() => {
      fireEvent.keyDown(dialog, { key: 'Tab' });
    });
    expect(screen.getByRole('tab', { name: 'Workflows' })).toHaveAttribute('aria-selected', 'true');
    act(() => {
      fireEvent.keyDown(dialog, { key: 'Tab', shiftKey: true });
    });
    expect(screen.getByRole('tab', { name: 'All' })).toHaveAttribute('aria-selected', 'true');
  });
});

describe('search helpers', () => {
  it('parseQuery reads known prefixes only', () => {
    expect(parseQuery('flow: invoice')).toEqual({ kind: 'flow', text: 'invoice' });
    expect(parseQuery('Workflow:x')).toEqual({ kind: 'flow', text: 'x' });
    expect(parseQuery('http://x')).toEqual({ kind: null, text: 'http://x' });
  });

  it('snippetParts decodes entities and never treats other tags as marks', () => {
    expect(snippetParts('a &lt;mark&gt; <mark>b &amp; c</mark> d')).toEqual([
      { text: 'a <mark> ', marked: false },
      { text: 'b & c', marked: true },
      { text: ' d', marked: false },
    ]);
  });
});
