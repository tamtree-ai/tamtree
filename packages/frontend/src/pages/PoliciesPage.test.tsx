import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { Policy } from '../lib/policies';
import { PoliciesPage } from './PoliciesPage';

const policy = (overrides: Partial<Policy>): Policy => ({
  id: '01980000-0000-7000-8000-000000000001',
  name: 'Customer promises',
  content_md: 'Never invent discounts.',
  enforcement: 'mandatory',
  version: 4,
  created_at: '2026-07-07T10:00:00',
  updated_at: '2026-07-07T10:00:00',
  ...overrides,
});

function stubApi(items: Policy[]) {
  const fetchMock = vi.fn().mockImplementation((_input: RequestInfo | URL, init?: RequestInit) => {
    if (init?.method === 'POST') {
      return Promise.resolve(
        new Response(JSON.stringify(policy({ id: 'new', name: 'Brand voice' })), {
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
      <MemoryRouter initialEntries={['/policies']}>
        <PoliciesPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('PoliciesPage', () => {
  it('lists policies with enforcement badge and version', async () => {
    stubApi([
      policy({}),
      policy({
        id: '01980000-0000-7000-8000-000000000002',
        name: 'Brand voice principles',
        enforcement: 'advisory',
        version: 6,
      }),
    ]);
    mount();

    expect(await screen.findByText('Customer promises', { selector: 'td' })).toBeTruthy();
    expect(screen.getByText('Brand voice principles')).toBeTruthy();
    expect(screen.getByText('Mandatory')).toBeTruthy();
    expect(screen.getByText('Advisory')).toBeTruthy();
    expect(screen.getByText('v4')).toBeTruthy();
    expect(screen.getByText('v6')).toBeTruthy();
  });

  it('shows the empty state before any policy exists', async () => {
    stubApi([]);
    mount();
    expect(await screen.findByText('No policies yet.')).toBeTruthy();
    expect(screen.getByText('Add your first policy')).toBeTruthy();
  });

  it('hides mandatory controls for non-admins', async () => {
    stubApi([policy({})]);
    mount();
    // A mandatory policy cannot be removed without the owner/admin role.
    const remove = (await screen.findByText('Remove')).closest('button');
    expect(remove).toBeTruthy();
    expect((remove as HTMLButtonElement).disabled).toBe(true);
    // The add form does not offer the mandatory enforcement option.
    fireEvent.click(screen.getByText('New policy'));
    expect(
      screen.getByText('Only owners and admins can set a policy as mandatory.'),
    ).toBeTruthy();
  });

  it('creates a policy from the add form', async () => {
    const fetchMock = stubApi([]);
    mount();
    fireEvent.click(await screen.findByText('New policy'));
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Brand voice' } });
    fireEvent.change(screen.getByLabelText('Policy text'), {
      target: { value: 'Stay on brand at all times.' },
    });
    fireEvent.click(screen.getByText('Save policy'));
    await screen.findByText('New policy');

    const post = fetchMock.mock.calls.find(([, init]) => (init as RequestInit)?.method === 'POST');
    expect(post).toBeTruthy();
    const body = JSON.parse(String((post![1] as RequestInit).body));
    expect(body).toEqual({
      name: 'Brand voice',
      content_md: 'Stay on brand at all times.',
      enforcement: 'advisory',
    });
  });

  it('edits an advisory policy through the drawer as a PATCH', async () => {
    const fetchMock = stubApi([policy({ enforcement: 'advisory', name: 'Brand voice' })]);
    mount();
    fireEvent.click(await screen.findByText('Edit'));
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Brand voice v2' } });
    fireEvent.click(screen.getByText('Save policy'));

    const patch = await vi.waitFor(() => {
      const call = fetchMock.mock.calls.find(
        ([, init]) => (init as RequestInit)?.method === 'PATCH',
      );
      if (!call) throw new Error('no PATCH yet');
      return call;
    });
    expect(String(patch[0])).toContain('/api/policies/01980000-0000-7000-8000-000000000001');
    const body = JSON.parse(String((patch[1] as RequestInit).body));
    expect(body).toEqual({
      name: 'Brand voice v2',
      content_md: 'Never invent discounts.',
      enforcement: 'advisory',
    });
  });
});
