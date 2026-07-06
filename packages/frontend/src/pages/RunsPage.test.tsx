import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { StudioRun } from '../lib/flows';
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
  ...overrides,
});

function stubRuns(items: StudioRun[]) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ items, next_cursor: null }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    ),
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
    stubRuns([
      run({}),
      run({
        id: '01980000-0000-7000-8000-000000000002',
        status: 'failed',
        flow_name: 'Invoice sync',
        step_count: 1,
        completed_at: '2026-07-06T10:00:13',
      }),
    ]);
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
    stubRuns([]);
    mount();
    expect(await screen.findByText('No runs yet.')).toBeTruthy();
    expect(screen.getByText('Go to workflows')).toBeTruthy();
  });
});
