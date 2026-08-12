import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { Persona } from '../lib/personas';
import { PersonasPage } from './PersonasPage';

const persona = (overrides: Partial<Persona>): Persona => ({
  id: '01980000-0000-7000-8000-000000000001',
  name: 'Support voice',
  content_md: 'Be warm and concise.',
  version: 1,
  created_at: '2026-07-07T10:00:00',
  updated_at: '2026-07-07T10:00:00',
  ...overrides,
});

function stubApi(items: Persona[]) {
  const fetchMock = vi.fn().mockImplementation((_input: RequestInfo | URL, init?: RequestInit) => {
    if (init?.method === 'POST') {
      return Promise.resolve(
        new Response(JSON.stringify(persona({ id: 'new', name: 'Sales voice' })), {
          status: 201,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    return Promise.resolve(
      new Response(JSON.stringify({ items }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/personas']}>
        <PersonasPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('PersonasPage', () => {
  /* The header flip, at runtime. The source rule in `page-conformance.test.ts`
     says this page renders its own `PageHeader` and never calls `usePageHeader`;
     this says what that buys — the shell bar is left showing a breadcrumb, so
     there is exactly one `<h1>` on screen rather than two saying the same thing. */
  it('renders exactly one <h1> — the shell bar keeps its breadcrumb', async () => {
    stubApi([persona({})]);
    mount();
    await screen.findByRole('heading', { level: 1 });
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
  });


  it('lists personas with version and updated time', async () => {
    stubApi([
      persona({}),
      persona({
        id: '01980000-0000-7000-8000-000000000002',
        name: 'Executive tone',
        version: 3,
        updated_at: '2026-07-07T12:00:00',
      }),
    ]);
    mount();

    expect(await screen.findByText('Support voice', { selector: 'td' })).toBeTruthy();
    expect(screen.getByText('Executive tone')).toBeTruthy();
    expect(screen.getByText('v1')).toBeTruthy();
    expect(screen.getByText('v3')).toBeTruthy();
  });

  it('shows the empty state before any persona exists', async () => {
    stubApi([]);
    mount();
    expect(await screen.findByText('No personas yet.')).toBeTruthy();
    expect(screen.getByText('Add your first persona')).toBeTruthy();
  });

  it('creates a persona from the add form', async () => {
    const fetchMock = stubApi([]);
    mount();
    fireEvent.click(await screen.findByText('Add persona'));
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Sales voice' } });
    fireEvent.change(screen.getByLabelText('Persona text'), {
      target: { value: 'Be upbeat and helpful.' },
    });
    fireEvent.click(screen.getByText('Save persona'));
    await screen.findByText('Add persona');

    const post = fetchMock.mock.calls.find(([, init]) => (init as RequestInit)?.method === 'POST');
    expect(post).toBeTruthy();
    const body = JSON.parse(String((post![1] as RequestInit).body));
    expect(body).toEqual({
      name: 'Sales voice',
      content_md: 'Be upbeat and helpful.',
    });
  });
});
