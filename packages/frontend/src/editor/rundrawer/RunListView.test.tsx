/**
 * The drawer's run list — B2 (rows), B4 (paging) and B5 (states).
 *
 * `useRunList` is exercised through the view rather than on its own: the
 * questions worth asking are "does a page change keep the rows" and "does an
 * error blank the table", and both are about what is on screen.
 */

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import type { ReactNode } from 'react';
import { MemoryRouter } from 'react-router';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { StudioRun } from '../../lib/flows';
import { RunListView } from './RunListView';
import { useRunList } from './useRunList';

function run(overrides: Partial<StudioRun> = {}): StudioRun {
  return {
    id: '01a00f00-0000-0000-0000-000000000000',
    flow_id: 'flow-1',
    flow_version: 0,
    status: 'succeeded',
    error: null,
    created_at: '2026-08-17T09:00:00Z',
    started_at: '2026-08-17T09:00:00Z',
    completed_at: '2026-08-17T09:00:02Z',
    flow_name: 'Nightly sync',
    trigger_type: 'manual',
    step_count: 4,
    tokens_in: 0,
    tokens_out: 0,
    total_cost_usd: 0,
    trust_status: 'clean',
    ...overrides,
  } as StudioRun;
}

/** Serves `/api/runs?…` from a list of pages, and records what was asked for. */
function stubRuns(pages: Array<{ items: StudioRun[]; next_cursor: string | null }>) {
  const calls: string[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((input: RequestInfo | URL) => {
      const url = String(input);
      calls.push(url);
      const cursor = new URL(url, 'http://x').searchParams.get('cursor');
      const index = cursor === null ? 0 : pages.findIndex((page) => page.next_cursor === cursor) + 1;
      const page = pages[index] ?? { items: [], next_cursor: null };
      return Promise.resolve(
        new Response(JSON.stringify(page), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      );
    }),
  );
  return calls;
}

function stubRunsFailing() {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation(() =>
      Promise.resolve(
        new Response(JSON.stringify({ error: { code: 'internal', message: 'boom' } }), {
          status: 500,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    ),
  );
}

/** The view plus the hook that feeds it, wired the way `FlowCanvas` wires them. */
function Harness({
  pageSize = 10,
  pinnedRunId = null,
  onSelect = () => {},
  filtered = false,
}: {
  pageSize?: number;
  pinnedRunId?: string | null;
  onSelect?: (runId: string) => void;
  filtered?: boolean;
}) {
  const list = useRunList({ flowId: 'flow-1', pageSize, enabled: true });
  return (
    <RunListView
      flowId="flow-1"
      list={list}
      pinnedRunId={pinnedRunId}
      onSelect={onSelect}
      filtered={filtered}
    />
  );
}

function mount(ui: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('RunListView — rows', () => {
  it('shows every execution of this flow, and what each one did', async () => {
    stubRuns([
      {
        items: [
          run({ id: 'aaaaaaaa-0000-0000-0000-000000000000', step_count: 4 }),
          run({
            id: 'bbbbbbbb-0000-0000-0000-000000000000',
            status: 'failed',
            error: {
              code: 'workflow.invalid_expression',
              message: 'The vendor refused the request.',
              node_id: 'enrich',
              attempt: '1',
            },
          }),
        ],
        next_cursor: null,
      },
    ]);
    mount(<Harness />);

    expect(await screen.findByText('#aaaaaa')).toBeInTheDocument();
    expect(screen.getByText('Succeeded')).toBeInTheDocument();
    expect(screen.getByText('4 steps')).toBeInTheDocument();
    // The Detail column is the point of the list: which run broke, and where.
    expect(screen.getByText('enrich —')).toBeInTheDocument();
    expect(screen.getByText('The vendor refused the request.')).toBeInTheDocument();
    // `flow_version: 0` is a manual test, in `RunsPage`'s words.
    expect(screen.getAllByText('Manual test').length).toBe(2);
  });

  it('asks the row for the run, by click and by keyboard', async () => {
    stubRuns([{ items: [run({ id: 'aaaaaaaa-0000-0000-0000-000000000000' })], next_cursor: null }]);
    const onSelect = vi.fn();
    mount(<Harness onSelect={onSelect} />);

    const row = (await screen.findByText('#aaaaaa')).closest('tr') as HTMLElement;
    fireEvent.click(row);
    expect(onSelect).toHaveBeenCalledWith('aaaaaaaa-0000-0000-0000-000000000000');

    fireEvent.keyDown(row, { key: 'Enter' });
    expect(onSelect).toHaveBeenCalledTimes(2);
  });

  it('says which row you came back from', async () => {
    stubRuns([
      {
        items: [
          run({ id: 'aaaaaaaa-0000-0000-0000-000000000000' }),
          run({ id: 'bbbbbbbb-0000-0000-0000-000000000000' }),
        ],
        next_cursor: null,
      },
    ]);
    mount(<Harness pinnedRunId="bbbbbbbb-0000-0000-0000-000000000000" />);

    const row = (await screen.findByText('#bbbbbb')).closest('tr') as HTMLElement;
    expect(row.getAttribute('aria-current')).toBe('true');
    expect(
      (screen.getByText('#aaaaaa').closest('tr') as HTMLElement).getAttribute('aria-current'),
    ).toBeNull();
  });

  it('links out to the page that does everything this list deliberately does not', async () => {
    stubRuns([{ items: [run()], next_cursor: null }]);
    mount(<Harness />);
    expect(
      (await screen.findByRole('link', { name: /See all in Runs/ })).getAttribute('href'),
    ).toBe('/runs?flow=flow-1');
  });
});

/* D1 — keyset, so Prev/Next and no numbered pages: `/api/runs` returns no
   total, and `pagination.tsx` states the rule. The drawer cannot say "248
   runs", and that cost is accepted rather than invented around. */
describe('RunListView — paging', () => {
  it('walks pages with Prev/Next, and never offers a page number', async () => {
    const calls = stubRuns([
      { items: [run({ id: 'aaaaaaaa-0000-0000-0000-000000000000' })], next_cursor: 'cursor-1' },
      { items: [run({ id: 'bbbbbbbb-0000-0000-0000-000000000000' })], next_cursor: null },
    ]);
    mount(<Harness pageSize={1} />);

    await screen.findByText('#aaaaaa');
    expect(screen.getByRole('button', { name: /Prev/ })).toBeDisabled();
    expect(screen.queryByRole('navigation')).toBeNull();

    fireEvent.click(screen.getByRole('button', { name: /Next/ }));
    expect(await screen.findByText('#bbbbbb')).toBeInTheDocument();
    expect(calls.some((url) => url.includes('cursor=cursor-1'))).toBe(true);
    // The end of the list is a disabled Next, not a page count.
    await waitFor(() => expect(screen.getByRole('button', { name: /Next/ })).toBeDisabled());

    // Back replays a cursor this session already saw — the server only ever
    // hands out the *next* one.
    fireEvent.click(screen.getByRole('button', { name: /Prev/ }));
    expect(await screen.findByText('#aaaaaa')).toBeInTheDocument();
  });

  it('asks for as many runs as the drawer has room for', async () => {
    const calls = stubRuns([{ items: [run()], next_cursor: null }]);
    mount(<Harness pageSize={7} />);
    await screen.findByText('#01a00f');
    expect(calls.some((url) => url.includes('limit=7'))).toBe(true);
  });
});

describe('RunListView — states', () => {
  it('says what to do when the flow has never run', async () => {
    stubRuns([{ items: [], next_cursor: null }]);
    mount(<Harness />);
    expect(await screen.findByText('No runs yet.')).toBeInTheDocument();
    expect(
      screen.getByText('Press Run — every execution of this workflow lands here.'),
    ).toBeInTheDocument();
  });

  it('says something different when it is the filters that emptied it', async () => {
    // "Nothing matched" is a different problem from "nothing exists", and
    // telling someone to press Run would be wrong advice.
    stubRuns([{ items: [], next_cursor: null }]);
    mount(<Harness filtered />);
    expect(await screen.findByText('No runs match these filters.')).toBeInTheDocument();
  });

  it('offers a retry when the list will not load', async () => {
    stubRunsFailing();
    mount(<Harness />);
    expect(await screen.findByText(/Couldn’t load this workflow’s runs/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument();
  });

  it('keeps the rows it has when a later page fails', async () => {
    stubRuns([
      { items: [run({ id: 'aaaaaaaa-0000-0000-0000-000000000000' })], next_cursor: 'cursor-1' },
    ]);
    mount(<Harness pageSize={1} />);
    await screen.findByText('#aaaaaa');

    stubRunsFailing();
    fireEvent.click(screen.getByRole('button', { name: /Next/ }));

    // The error says so, and the table is still there — blanking it because
    // one refetch failed throws away what the reader was looking at.
    expect(await screen.findByText(/Couldn’t load this workflow’s runs/)).toBeInTheDocument();
    expect(screen.getByText('#aaaaaa')).toBeInTheDocument();
  });

  it('draws a table-shaped skeleton, not the word Loading', async () => {
    stubRuns([{ items: [run()], next_cursor: null }]);
    const { container } = mount(<Harness />);
    expect(screen.queryByText(/^Loading/)).toBeNull();
    expect(container.querySelector('[aria-hidden]')).not.toBeNull();
    await screen.findByText('#01a00f');
  });
});

/* D6 — no sort control. The source is keyset-paginated newest-first, so a sort
   over the one page in hand misrepresents the set; an honest one needs a server
   `order` param and a per-column cursor. "See all in Runs →" is the way out. */
describe('RunListView — what it deliberately does not do', () => {
  it('offers no column sorting', async () => {
    stubRuns([{ items: [run()], next_cursor: null }]);
    mount(<Harness />);
    await screen.findByText('#01a00f');
    const head = screen.getByText('Started').closest('thead') as HTMLElement;
    expect(within(head).queryByRole('button')).toBeNull();
  });

  it('names no total it cannot count', async () => {
    stubRuns([{ items: [run()], next_cursor: 'cursor-1' }]);
    mount(<Harness />);
    await screen.findByText('#01a00f');
    expect(screen.queryByText(/of \d+/)).toBeNull();
  });
});
