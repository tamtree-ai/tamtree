import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { ModelProfile } from '../lib/models';
import { ModelsPage } from './ModelsPage';

const profile = (overrides: Partial<ModelProfile>): ModelProfile => ({
  id: '01980000-0000-7000-8000-000000000001',
  name: 'FakeModel (dev)',
  provider: 'fake',
  model: 'fakemodel',
  params: {},
  is_default: true,
  has_credential: false,
  created_at: '2026-07-07T10:00:00',
  updated_at: '2026-07-07T10:00:00',
  ...overrides,
});

function stubApi(items: ModelProfile[]) {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith('/test')) {
      return Promise.resolve(
        new Response(JSON.stringify({ ok: true, message: 'connected', latency_ms: 42 }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    if (init?.method === 'POST') {
      return Promise.resolve(
        new Response(JSON.stringify(profile({ id: 'new', name: 'Fast drafts' })), {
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
      <MemoryRouter initialEntries={['/models']}>
        <ModelsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('ModelsPage', () => {
  it('lists profiles with provider, key status, and default toggle', async () => {
    stubApi([
      profile({}),
      profile({
        id: '01980000-0000-7000-8000-000000000002',
        name: 'Sonnet',
        provider: 'anthropic',
        model: 'claude-sonnet-5',
        is_default: false,
        has_credential: true,
      }),
    ]);
    mount();

    expect(await screen.findByText('FakeModel (dev)', { selector: 'td' })).toBeTruthy();
    expect(screen.getByText('Sonnet')).toBeTruthy();
    expect(screen.getByText('Anthropic · claude-sonnet-5')).toBeTruthy();
    expect(screen.getByText('Key saved')).toBeTruthy();
    expect(screen.getByText('No key')).toBeTruthy();
    expect(screen.getByLabelText('Use Sonnet by default')).toBeTruthy();
  });

  it('shows the empty state before any model exists', async () => {
    stubApi([]);
    mount();
    expect(await screen.findByText('No models yet.')).toBeTruthy();
    expect(screen.getByText('Add your first model')).toBeTruthy();
  });

  it('tests a connection and shows the latency', async () => {
    stubApi([profile({})]);
    mount();
    fireEvent.click(await screen.findByText('Test connection'));
    expect(await screen.findByText('Connected (42 ms)')).toBeTruthy();
  });

  it('creates a profile from the add form', async () => {
    const fetchMock = stubApi([]);
    mount();
    fireEvent.click(await screen.findByText('Add model'));
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Fast drafts' } });
    fireEvent.change(screen.getByLabelText('Model'), { target: { value: 'claude-haiku-4-5' } });
    fireEvent.change(screen.getByLabelText('API key'), { target: { value: 'sk-ant-secret' } });
    fireEvent.click(screen.getByText('Save model'));
    await screen.findByText('Add model'); // form closes after the save resolves

    const post = fetchMock.mock.calls.find(([, init]) => (init as RequestInit)?.method === 'POST');
    expect(post).toBeTruthy();
    const body = JSON.parse(String((post![1] as RequestInit).body));
    expect(body).toEqual({
      name: 'Fast drafts',
      provider: 'anthropic',
      model: 'claude-haiku-4-5',
      params: {},
      api_key: 'sk-ant-secret',
    });
  });
});
