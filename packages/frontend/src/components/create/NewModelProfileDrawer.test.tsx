import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { ModelProfile } from '../../lib/models';
import { NewModelProfileDrawer } from './NewModelProfileDrawer';

const profile = (overrides: Partial<ModelProfile>): ModelProfile => ({
  id: 'new-profile',
  name: 'Fast drafts',
  provider: 'anthropic',
  model: 'claude-sonnet-5',
  params: {},
  is_default: false,
  has_credential: true,
  modality: 'chat',
  created_at: '2026-07-07T10:00:00',
  updated_at: '2026-07-07T10:00:00',
  ...overrides,
});

function stubApi() {
  const fetchMock = vi.fn().mockImplementation((_input: RequestInfo | URL, init?: RequestInit) => {
    if (init?.method === 'POST') {
      return Promise.resolve(
        new Response(JSON.stringify(profile({})), {
          status: 201,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }
    return Promise.resolve(new Response(JSON.stringify({ items: [] }), { status: 200 }));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const onCreated = vi.fn();
  const onClose = vi.fn();
  const invalidateSpy = vi.spyOn(client, 'invalidateQueries');
  render(
    <QueryClientProvider client={client}>
      <NewModelProfileDrawer isOpen onClose={onClose} onCreated={onCreated} />
    </QueryClientProvider>,
  );
  return { onCreated, onClose, invalidateSpy };
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('NewModelProfileDrawer', () => {
  it('creates a model profile, invalidates both the models and model-profiles caches, and calls onCreated', async () => {
    stubApi();
    const { onCreated, invalidateSpy } = mount();

    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Fast drafts' } });
    fireEvent.change(screen.getByLabelText('Model'), { target: { value: 'claude-sonnet-5' } });
    fireEvent.click(screen.getByRole('button', { name: 'Create' }));

    await vi.waitFor(() => expect(onCreated).toHaveBeenCalledTimes(1));
    expect(onCreated.mock.calls[0][0]).toMatchObject({ id: 'new-profile', name: 'Fast drafts' });

    // The query-key gotcha this drawer exists to fix: the agent page's Select
    // reads ['models'], not ['model-profiles'] (ModelsPage's own key) - both
    // must be invalidated or the new profile never shows up where it matters.
    const invalidatedKeys = invalidateSpy.mock.calls.map((call) => call[0]?.queryKey);
    expect(invalidatedKeys).toContainEqual(['models']);
    expect(invalidatedKeys).toContainEqual(['model-profiles']);
  });

  it('disables Create until name and model are both filled', () => {
    stubApi();
    mount();
    expect(screen.getByRole('button', { name: 'Create' })).toBeDisabled();
  });
});
