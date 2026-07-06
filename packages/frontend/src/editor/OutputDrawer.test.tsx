import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { OutputDrawer } from './OutputDrawer';
import type { NodeRunState } from './run';

const state = (overrides: Partial<NodeRunState> = {}): NodeRunState => ({
  status: 'succeeded',
  outputRef: 'ref',
  durationMs: 42,
  stepStatus: 'succeeded',
  ...overrides,
});

function mount(nodeState: NodeRunState) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <OutputDrawer runId="run-1" nodeId="greet" state={nodeState} />
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('OutputDrawer', () => {
  it('renders the fetched items grouped by port', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            node_id: 'greet',
            output_ref: 'ref',
            ports: { main: [{ json: { greeting: 'hello' } }] },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      ),
    );
    mount(state());
    expect(screen.getByText('greet')).toBeInTheDocument();
    expect(screen.getByText('42 ms')).toBeInTheDocument();
    await waitFor(() => expect(screen.getByText(/main → 1 item/)).toBeInTheDocument());
    expect(screen.getByText(/"greeting": "hello"/)).toBeInTheDocument();
    expect(vi.mocked(fetch)).toHaveBeenCalledWith(
      '/api/runs/run-1/nodes/greet/output',
      expect.anything(),
    );
  });

  it('does not fetch while the node is still running', () => {
    const fetchMock = vi.fn();
    vi.stubGlobal('fetch', fetchMock);
    mount(state({ status: 'running', durationMs: null }));
    expect(screen.getByText('Running…')).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('shows the empty message when a step produced nothing', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ node_id: 'greet', output_ref: null, ports: {} }), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    );
    mount(state({ status: 'failed', stepStatus: 'failed' }));
    await waitFor(() =>
      expect(screen.getByText(/produced no output items/)).toBeInTheDocument(),
    );
  });
});
