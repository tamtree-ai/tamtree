import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { StudioRun, TriggerAttention } from '../lib/flows';
import { RunsPage } from './RunsPage';

const run = (overrides: Partial<StudioRun>): StudioRun => ({
  id: '01980000-0000-7000-8000-000000000001',
  flow_id: 'flow-1',
  flow_version: 0,
  status: 'succeeded',
  error: null,
  created_at: '2026-07-06T10:00:00',
  started_at: '2026-07-06T10:00:01',
  completed_at: '2026-07-06T10:00:03',
  flow_name: 'Support Assistant',
  trigger_type: 'api',
  step_count: 2,
  tokens_in: 0,
  tokens_out: 0,
  total_cost_usd: 0,
  ...overrides,
});

const attentionItem = (overrides: Partial<TriggerAttention> = {}): TriggerAttention => ({
  trigger_id: 'trigger-1',
  flow_id: 'flow-9',
  flow_name: 'Order feed',
  kind: 'polling',
  node_id: 'poll',
  last_fire_at: '2026-07-06T10:00:00',
  last_status: 'error',
  last_error: 'the endpoint could not be reached',
  ...overrides,
});

/** Route the stubbed fetch by URL: the page loads runs *and* the workspace
 *  "needs attention" strip, so the two endpoints must answer independently. */
function stubApi(opts: { runs?: StudioRun[]; attention?: TriggerAttention[] } = {}) {
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL) => {
      const url = typeof input === 'string' ? input : input.toString();
      const body = url.includes('/api/triggers/attention')
        ? { items: opts.attention ?? [] }
        : { items: opts.runs ?? [], next_cursor: null };
      return Promise.resolve(
        new Response(JSON.stringify(body), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }),
  );
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={['/runs']}>
        <RunsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('RunsPage', () => {
  it('lists runs with workflow name, status, trigger, steps, and duration', async () => {
    stubApi({
      runs: [
        run({}),
        run({
          id: '01980000-0000-7000-8000-000000000002',
          status: 'failed',
          flow_name: 'Invoice sync',
          step_count: 1,
          completed_at: '2026-07-06T10:00:13',
        }),
      ],
    });
    mount();

    expect(await screen.findByText('Support Assistant')).toBeTruthy();
    expect(screen.getByText('Invoice sync')).toBeTruthy();
    expect(screen.getByText('Succeeded')).toBeTruthy();
    expect(screen.getByText('Failed')).toBeTruthy();
    expect(screen.getAllByText('Manual test')).toHaveLength(2); // flow_version 0
    expect(screen.getByText('2.0 s')).toBeTruthy(); // 10:00:01 → 10:00:03
    expect(screen.getByText('12 s')).toBeTruthy(); // 10:00:01 → 10:00:13
  });

  it('shows the empty state before any run exists', async () => {
    stubApi({});
    mount();
    expect(await screen.findByText('No runs yet.')).toBeTruthy();
    expect(screen.getByText('Go to workflows')).toBeTruthy();
  });

  it('warns above the list when a workflow has stopped triggering', async () => {
    stubApi({
      runs: [run({})],
      attention: [attentionItem()],
    });
    mount();

    expect(await screen.findByText('1 workflow isn’t triggering')).toBeTruthy();
    // The failing trigger's flow + sanitized reason are shown, linking to its editor.
    expect(screen.getByText('Order feed')).toBeTruthy();
    expect(screen.getByText('the endpoint could not be reached')).toBeTruthy();
    const link = screen.getByText('Order feed').closest('a');
    expect(link?.getAttribute('href')).toBe('/flows/flow-9/edit');
  });

  it('does not render the attention strip when every trigger is healthy', async () => {
    stubApi({ runs: [run({})], attention: [] });
    mount();
    expect(await screen.findByText('Support Assistant')).toBeTruthy();
    expect(screen.queryByText(/isn’t triggering|aren’t triggering/)).toBeNull();
  });
});
