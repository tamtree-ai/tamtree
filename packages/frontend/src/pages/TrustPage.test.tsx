import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';

import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ToastProvider } from '../components/ui';

import { TrustPage } from './TrustPage';
import { HeaderHarness } from '../test/header-harness';
import { withPermissions } from '../test/permissions';

function json(body: unknown) {
  return Promise.resolve(
    new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } }),
  );
}

function stubApi({ byBucket = [] as unknown[] } = {}) {
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.startsWith('/api/auth/me')) {
      return json(withPermissions({
        id: 'u1',
        email: 'a@example.com',
        name: 'Admin',
        workspace_id: 'w1',
        workspace_name: 'Acme',
        role: 'admin',
      }));
    }
    if (url.startsWith('/api/guardrails/judge-profile')) return json({ profile_name: null });
    if (url.startsWith('/api/guardrails/stats')) {
      return json({
        days: 7,
        actions_taken: 0,
        by_action: {},
        by_detector: {},
        detector_errors: 0,
        by_bucket: byBucket,
      });
    }
    if (url.startsWith('/api/guardrails/summary')) {
      return json({ summary: null, fingerprint: null, model_profile: null, days: null, created_at: null });
    }
    if (url.startsWith('/api/guardrails')) return json({ items: [] });
    return json({ items: [] });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <MemoryRouter initialEntries={['/trust']}>
          <HeaderHarness>
            <TrustPage />
          </HeaderHarness>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('TrustPage', () => {
  /* The header flip, at runtime. The source rule in `page-conformance.test.ts`
     says this page renders its own `PageHeader` and never calls `usePageHeader`;
     this says what that buys — the shell bar is left showing a breadcrumb, so
     there is exactly one `<h1>` on screen rather than two saying the same thing. */
  it('renders exactly one <h1> — the shell bar keeps its breadcrumb', async () => {
    stubApi();
    mount();
    await screen.findByRole('heading', { name: 'Trust' });
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
  });


  it('renders the header, setup banner, recent activity, and your rules', async () => {
    stubApi();
    mount();

    expect(screen.getByRole('heading', { name: 'Trust' })).toBeTruthy();
    expect(await screen.findByText(/isn.t set up yet/)).toBeTruthy();
    // D2: the mechanical summary sits between the setup banner and recent
    // activity (decision 0b's section order).
    expect(await screen.findByText('Counted from your data · always current')).toBeTruthy();
    expect(screen.getByText('Recent activity')).toBeTruthy();
    expect(await screen.findByText('Your rules')).toBeTruthy();
    expect(screen.getByText('Voice & brand')).toBeTruthy();
    expect(screen.getByText('Safety & privacy')).toBeTruthy();
    expect(screen.getByText('Quality & accuracy')).toBeTruthy();
    expect(screen.getByText('Activity log')).toBeTruthy();
    expect(screen.getByText('Wider protections')).toBeTruthy();
    expect(screen.getByText('Change history')).toBeTruthy();
  });

  it('opens the add-rule wizard from the header button (T16-18)', async () => {
    stubApi();
    mount();

    fireEvent.click(screen.getByRole('button', { name: 'Add a rule' }));
    expect(await screen.findByRole('dialog', { name: 'Add a rule' })).toBeTruthy();
    expect(screen.getByRole('radiogroup', { name: 'What kind of rule?' })).toBeTruthy();
  });

  // U1: RecentActivity's range switch used to be the only thing that read
  // it — RuleGroups and ActivityFeed each held their own hardcoded 14-day
  // window, so the numbers on screen could silently disagree.
  it('shares one time window across recent activity, your rules, and the activity log', async () => {
    const fetchMock = stubApi();
    mount();

    await screen.findByText('Recent activity');
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some((call) => String(call[0]).includes('/api/guardrails/stats?days=7')),
      ).toBe(true),
    );

    fetchMock.mockClear();
    fireEvent.click(screen.getByRole('button', { name: '24 hours' }));

    // Both the hero-tile/chart query (with a bucket) and RuleGroups' stats
    // query (without one) now read the same 1-day window.
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(
          (call) => String(call[0]).includes('/api/guardrails/stats?days=1') && !String(call[0]).includes('bucket'),
        ),
      ).toBe(true),
    );
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(
          (call) => String(call[0]).includes('/api/guardrails/stats?days=1&bucket=hour'),
        ),
      ).toBe(true),
    );
  });

  it('narrows the activity log to a clicked chart bucket, with a way to clear it', async () => {
    const fetchMock = stubApi({
      byBucket: [
        {
          start: '2026-07-20T00:00:00Z',
          stepped_in: 3,
          redacted: 2,
          blocked: 1,
          to_human: 0,
          errored: 0,
        },
      ],
    });
    mount();

    const spot = await screen.findByRole('button', { name: /blocked or pulled back/ });
    fireEvent.click(spot);

    expect(await screen.findByText(/Narrowed to the period you selected/)).toBeTruthy();
    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(
          (call) =>
            String(call[0]).includes('/api/guardrail-events') && String(call[0]).includes('from='),
        ),
      ).toBe(true),
    );

    fireEvent.click(screen.getByText('Clear'));
    expect(screen.queryByText(/Narrowed to the period you selected/)).toBeNull();
  });
});
