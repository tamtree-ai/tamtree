/**
 * E3's half of jump-to-failure: the tree can name a failure the canvas cannot
 * select, and the two answers are allowed to differ.
 *
 * The rest of `useRunTree` is covered where it is drawn (`RunDrawer`,
 * `RunTree`) and where its logic is pure (`run-tree`, `tree-state`); what needs
 * a hook test is exactly the part that coordinates the two surfaces.
 */

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { StepOut } from '../../lib/flows';
import { useRunTree } from './useRunTree';

/* Only the fetch is faked. `run-tree.ts` reads the real path separators from
   the same module, and a wholesale mock would have the tree parse `enrich.inner`
   as one flat name — the exact nesting these tests are about. */
const getRunSteps = vi.hoisted(() => vi.fn());
vi.mock('../../lib/flows', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../lib/flows')>()),
  getRunSteps,
}));

function step(node_id: string, overrides: Partial<StepOut> = {}): StepOut {
  return {
    step_index: 0,
    node_id,
    node_type: 'tamtree.set_fields',
    status: 'succeeded',
    output_ref: null,
    duration_ms: 10,
    error: null,
    tokens_in: 0,
    tokens_out: 0,
    cost_usd: 0,
    model: null,
    provider: null,
    started_at: null,
    finished_at: null,
    iteration: null,
    items_in: null,
    items_out: null,
    ports: null,
    ...overrides,
  };
}

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

const CANVAS = ['fetch', 'enrich'];

function mount(items: StepOut[], onSelectStep = vi.fn()) {
  getRunSteps.mockResolvedValue({ items });
  const view = renderHook(
    ({ selectedId }: { selectedId: string | null }) =>
      useRunTree({
        runId: 'run-1',
        live: null,
        canvasNodeIds: CANVAS,
        selectedId,
        onSelectStep,
        finished: true,
      }),
    { wrapper, initialProps: { selectedId: null as string | null } },
  );
  return { ...view, onSelectStep };
}

afterEach(() => {
  vi.clearAllMocks();
});

describe('useRunTree — jump to failure', () => {
  it('has nothing to jump to when the run did not fail', async () => {
    const { result } = mount([step('fetch'), step('enrich')]);
    await waitFor(() => expect(result.current.root).not.toBeNull());
    expect(result.current.failure).toBeNull();
    expect(result.current.revealFailure()).toBeNull();
  });

  /* A9: opening a failed run lands *on* the failure, without a click.
     `revealFailure` (below) is the way back after scrolling off; this is
     arrival. Before it, a failed run auto-*expanded* to the row that threw and
     then left the detail pane answering about the run root — so "open the step
     that failed" delivered the reader to a tree scrolled to their answer, with
     the pane showing something else. */
  it('opens on the failure without being asked', async () => {
    const { result } = mount([
      step('fetch'),
      step('enrich', { status: 'failed', error: { message: 'boom' } }),
    ]);
    await waitFor(() => expect(result.current.focused?.id).toBe('enrich'));
    expect(result.current.view).toBe('output');
  });

  it('leaves a row the reader chose afterwards alone', async () => {
    const { result } = mount([
      step('fetch'),
      step('enrich', { status: 'failed', error: { message: 'boom' } }),
    ]);
    await waitFor(() => expect(result.current.focused?.id).toBe('enrich'));

    // Once per failure, not once per render: reading a different row must not
    // be undone by the next poll of the same failed run.
    const fetchRow = result.current.rows.find(
      (row) => row.kind === 'node' && row.node.id === 'fetch',
    );
    act(() => result.current.select((fetchRow as { node: typeof result.current.root }).node!));
    expect(result.current.focused?.id).toBe('fetch');
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(result.current.focused?.id).toBe('fetch');
  });

  it('focuses the step that actually threw and pans to its own tile', async () => {
    const { result } = mount([
      step('fetch'),
      step('enrich', { status: 'failed', error: { message: 'boom' } }),
    ]);
    await waitFor(() => expect(result.current.root).not.toBeNull());

    let panTo: string | null = null;
    act(() => {
      panTo = result.current.revealFailure();
    });
    expect(panTo).toBe('enrich');
    expect(result.current.focused?.id).toBe('enrich');
  });

  /* The case the whole thing exists for: the step that threw is inside a
     sub-flow, so the canvas has no tile for it. The tree gets the real row and
     the canvas gets the outermost step standing in for it — a jump that
     selected the sub-flow row in *both* surfaces would throw away the only
     answer either of them has to "which step". */
  it('stands the nearest ancestor in when the failure has no tile', async () => {
    const { result } = mount([
      step('fetch'),
      step('enrich.inner.boom', { status: 'failed', error: { message: 'boom' } }),
      step('enrich', { status: 'failed' }),
    ]);
    await waitFor(() => expect(result.current.root).not.toBeNull());

    let panTo: string | null = null;
    act(() => {
      panTo = result.current.revealFailure();
    });
    // The canvas selects what it can…
    expect(panTo).toBe('enrich');
    // …and the drawer keeps the row that actually threw.
    expect(result.current.failure?.id).toBe('enrich.inner.boom');
    expect(result.current.focused?.id).toBe('enrich.inner.boom');
  });

  /* And it survives the selection that follows. Selecting `enrich` normally
     pulls the detail pane onto `enrich`'s own row (A5, the canvas half); when
     the focus is already *inside* `enrich`, that would undo the jump one render
     after it landed. */
  it('keeps a deeper focus when the canvas selection catches up', async () => {
    const { result, rerender } = mount([
      step('fetch'),
      step('enrich.inner.boom', { status: 'failed', error: { message: 'boom' } }),
      step('enrich', { status: 'failed' }),
    ]);
    await waitFor(() => expect(result.current.root).not.toBeNull());
    act(() => {
      result.current.revealFailure();
    });

    rerender({ selectedId: 'enrich' });
    expect(result.current.focused?.id).toBe('enrich.inner.boom');

    // A different step still moves it — the rule is "already inside", not
    // "never follow the canvas".
    rerender({ selectedId: 'fetch' });
    expect(result.current.focused?.id).toBe('fetch');
  });
});
