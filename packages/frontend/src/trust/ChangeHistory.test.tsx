import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { AuditEntry } from '../lib/workspace';
import { ChangeHistory } from './ChangeHistory';

const entry = (overrides: Partial<AuditEntry> & { id: string }): AuditEntry => ({
  action: 'policy.update',
  actor_user_id: 'u1',
  actor_name: 'Jamie',
  actor_role: 'admin',
  target_type: 'policy',
  target_id: 'p1',
  outcome: 'success',
  metadata: { name: 'Refund promises' },
  created_at: new Date().toISOString(),
  ...overrides,
});

interface Stub {
  role?: string;
  items?: AuditEntry[];
}

function json(body: unknown) {
  return Promise.resolve(
    new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } }),
  );
}

function stubApi(stub: Stub = {}) {
  const { role = 'admin', items = [] } = stub;
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.startsWith('/api/auth/me')) {
      return json({ id: 'u1', email: 'a@example.com', name: 'Admin', workspace_id: 'w1', workspace_name: 'Acme', role });
    }
    if (url.startsWith('/api/audit')) return json({ items, next_before: null });
    return json({ items: [] });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/trust']}>
        <ChangeHistory />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('ChangeHistory', () => {
  it('is admin-only and never asks the admin-only route for anyone else', async () => {
    const fetchMock = stubApi({ role: 'editor' });
    mount();

    expect(await screen.findByText('Only workspace admins can see this.')).toBeTruthy();
    expect(fetchMock.mock.calls.some(([url]) => String(url).startsWith('/api/audit'))).toBe(false);
  });

  it('stays collapsed and does not fetch until an admin opens it', async () => {
    const fetchMock = stubApi({
      role: 'admin',
      items: [entry({ id: 'a1' })],
    });
    mount();

    expect(await screen.findByText('Change history')).toBeTruthy();
    expect(fetchMock.mock.calls.some(([url]) => String(url).startsWith('/api/audit'))).toBe(false);

    fireEvent.click(screen.getByText('Change history'));
    await waitFor(() =>
      expect(fetchMock.mock.calls.some(([url]) => String(url).startsWith('/api/audit'))).toBe(true),
    );
  });

  it('shows a mandatory-policy edit in plain language, and only the mandatory-change gap once', async () => {
    stubApi({
      items: [entry({ id: 'a1', action: 'policy.update', metadata: { name: 'Refund promises' } })],
    });
    mount();

    fireEvent.click(await screen.findByText('Change history'));
    expect(await screen.findByText('edited')).toBeTruthy();
    expect(screen.getByText('Refund promises')).toBeTruthy();
    expect(screen.getByText('Jamie')).toBeTruthy();
    expect(
      screen.getByText(/Only changes to a mandatory policy are recorded here/),
    ).toBeTruthy();
  });

  it('reads a denied attempt as blocked, in the infinitive, never past tense', async () => {
    stubApi({
      items: [
        entry({
          id: 'a1',
          action: 'guardrail.disable',
          target_type: 'guardrail',
          target_id: 'policy_compliance',
          outcome: 'denied',
          metadata: { reason: 'mandatory_policy_exists' },
        }),
      ],
    });
    mount();

    fireEvent.click(await screen.findByText('Change history'));
    expect(await screen.findByText('tried to turn off — blocked')).toBeTruthy();
    // The detector's plain-language name, not its slug.
    expect(screen.getByText('Follows your policies')).toBeTruthy();
  });

  it('filters out audit rows that are not about a policy or a guardrail', async () => {
    stubApi({
      items: [
        entry({ id: 'a1', target_type: 'workspace', target_id: null, metadata: { name: 'Acme' } }),
      ],
    });
    mount();

    fireEvent.click(await screen.findByText('Change history'));
    expect(await screen.findByText('No changes in the selected range.')).toBeTruthy();
  });
});
