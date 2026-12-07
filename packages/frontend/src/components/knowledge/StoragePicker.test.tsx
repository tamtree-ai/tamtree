import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { StoragePicker } from './StoragePicker';

/** A store that can be tested, as the inventory serves it. */
const STORE = {
  name: 'acmevector',
  family: 'vector_stores',
  tier: 'code',
  declared: true,
  capabilities: null,
  plugin: 'tamtree-acme',
  enabled: true,
  manifest: {
    name: 'acmevector',
    display_name: 'AcmeVector',
    description: 'A store.',
    icon: null,
    version: 1,
    tier: 'code',
    group_label: 'Bring your own',
    badges: [],
    params: [],
    credentials: [],
    supports_probe: true,
    docs_url: null,
  },
};

function stub(probeOk: boolean) {
  const json = (body: unknown, status = 200) =>
    Promise.resolve(
      new Response(JSON.stringify(body), {
        status,
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.includes('/probe')) {
      return json(
        probeOk
          ? { ok: true, detail: 'Connected.', capabilities: null }
          : { ok: false, detail: 'Could not reach the store at that address.', capabilities: null },
      );
    }
    if (url.includes('family=vector_stores')) return json({ items: [STORE] });
    if (url.endsWith('/api/vector-store-connections') && init?.method === 'POST') {
      return json({ id: 'c1', name: 'Team store', provider: 'acmevector', params: {} }, 201);
    }
    return json({ items: [] });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const onChange = vi.fn();
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <StoragePicker
          value={{ vector_store: '', vector_store_connection_id: null }}
          onChange={onChange}
        />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return onChange;
}

const saved = (fetchMock: ReturnType<typeof vi.fn>) =>
  fetchMock.mock.calls.some(
    ([u, init]) =>
      String(u).endsWith('/api/vector-store-connections') &&
      (init as RequestInit | undefined)?.method === 'POST',
  );

async function fillAndSave() {
  fireEvent.click(await screen.findByRole('button', { name: 'Connect your own' }));
  fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Team store' } });
  fireEvent.click(screen.getByRole('button', { name: 'Save connection' }));
}

afterEach(() => vi.unstubAllGlobals());

describe('StoragePicker — test on save (3.3)', () => {
  it('tests a connection before saving it, and saves one that passes', async () => {
    const fetchMock = stub(true);
    const onChange = mount();
    await fillAndSave();
    await waitFor(() => expect(saved(fetchMock)).toBe(true));
    const probed = fetchMock.mock.calls.findIndex(([u]) => String(u).includes('/probe'));
    const posted = fetchMock.mock.calls.findIndex(
      ([u, init]) =>
        String(u).endsWith('/api/vector-store-connections') &&
        (init as RequestInit | undefined)?.method === 'POST',
    );
    expect(probed).toBeGreaterThanOrEqual(0);
    expect(probed).toBeLessThan(posted);
    await waitFor(() =>
      expect(onChange).toHaveBeenCalledWith({
        vector_store: 'acmevector',
        vector_store_connection_id: 'c1',
      }),
    );
  });

  it('refuses one that fails, says why, and offers to save it untested', async () => {
    const fetchMock = stub(false);
    mount();
    await fillAndSave();
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Not saved: the connection test failed. Could not reach the store at that address.',
    );
    expect(saved(fetchMock)).toBe(false);

    fireEvent.click(screen.getByRole('button', { name: 'Save without testing' }));
    await waitFor(() => expect(saved(fetchMock)).toBe(true));
  });
});
