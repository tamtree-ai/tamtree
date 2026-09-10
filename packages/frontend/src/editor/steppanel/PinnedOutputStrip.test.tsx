import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { NodeRunState } from '../run';
import { PinnedOutputStrip } from './PinnedOutputStrip';

vi.mock('../../lib/flows', () => ({
  getNodeOutput: vi.fn(),
}));

const { getNodeOutput } = await import('../../lib/flows');

const SUCCEEDED: NodeRunState = {
  status: 'succeeded',
  outputRef: null,
  durationMs: 1200,
  stepStatus: 'succeeded',
  error: null,
  startedAt: null,
};

const ANSWER = [{ json: { text: 'the drafted post' } }];

function strip(props: Partial<Parameters<typeof PinnedOutputStrip>[0]> = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <PinnedOutputStrip nodeId="draft" onPinnedChange={vi.fn()} {...props} />
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.mocked(getNodeOutput).mockReset();
});

describe('PinnedOutputStrip', () => {
  it('offers nothing when there is no run and no pin', () => {
    const { container } = strip();
    expect(container).toBeEmptyDOMElement();
    expect(getNodeOutput).not.toHaveBeenCalled();
  });

  it('pins what the step returned in the run in view', async () => {
    vi.mocked(getNodeOutput).mockResolvedValue({
      node_id: 'draft',
      output_ref: null,
      ports: { main: ANSWER },
    });
    const onPinnedChange = vi.fn();
    strip({ runId: 'run_1', runState: SUCCEEDED, onPinnedChange });

    fireEvent.click(await screen.findByRole('button', { name: 'Pin output' }));
    expect(onPinnedChange).toHaveBeenCalledWith(ANSWER);
  });

  it('says what the pin saves on a step whose cost is a model call', async () => {
    vi.mocked(getNodeOutput).mockResolvedValue({
      node_id: 'draft',
      output_ref: null,
      ports: { main: ANSWER },
    });
    strip({ runId: 'run_1', runState: SUCCEEDED, callsModel: true });

    expect(await screen.findByText(/instead of calling the model again/)).toBeInTheDocument();
  });

  /* The failure mode pinning exists to have: a step that answers from last
     week while its prompt is being edited. The tile badge is not enough — the
     prompt is edited in this panel, so the panel has to say it. */
  it('says out loud that a pinned step will not run', () => {
    strip({ pinnedItems: ANSWER, callsModel: true });

    expect(screen.getByText(/won’t run/)).toBeInTheDocument();
    expect(screen.getByText(/1 item/)).toBeInTheDocument();
    expect(getNodeOutput).not.toHaveBeenCalled();
  });

  it('clears the pin rather than writing an empty one', () => {
    const onPinnedChange = vi.fn();
    strip({ pinnedItems: ANSWER, onPinnedChange });

    fireEvent.click(screen.getByRole('button', { name: 'Unpin' }));
    expect(onPinnedChange).toHaveBeenCalledWith(null);
  });

  /* A failed step's output is the failure. Pinning it would replay the failure
     forever, and the step that could stop doing so never runs again. */
  it('does not offer a pin for a step that failed', () => {
    const { container } = strip({
      runId: 'run_1',
      runState: { ...SUCCEEDED, status: 'failed', stepStatus: 'failed', error: 'boom' },
    });

    expect(container).toBeEmptyDOMElement();
    expect(getNodeOutput).not.toHaveBeenCalled();
  });

  /* Read-only callers (the crew inspector, a published-version view) hand no
     writer. A strip that is entirely a control has nothing left to be. */
  it('renders nothing when the caller cannot persist a pin', () => {
    const { container } = strip({ pinnedItems: ANSWER, onPinnedChange: undefined });
    expect(container).toBeEmptyDOMElement();
  });
});
