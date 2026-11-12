import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { RunBody, type RunBodyProps } from './RunBody';
import type { RunNode } from '../../components/runs/runtree/run-tree';
import { visibleRows } from '../../components/runs/runtree/tree-state';
import type { RunTreeController } from './useRunTree';

const ROOT: RunNode = {
  id: '',
  kind: 'run',
  label: 'Run #a1',
  path: '',
  status: 'succeeded',
  children: [{ id: 'gate', kind: 'step', label: 'gate', path: 'gate', stepId: 'gate', status: 'running' }],
};

function controller(overrides: Partial<RunTreeController> = {}): RunTreeController {
  return {
    root: ROOT,
    steps: [],
    rows: visibleRows(ROOT, { overrides: {} }),
    canvasFacts: new Map(),
    nodeStates: new Map(),
    graph: { nodes: new Map(), edges: new Map() } as unknown as RunTreeController['graph'],
    loading: false,
    failed: false,
    focused: ROOT,
    failure: null,
    revealFailure: vi.fn(() => null),
    select: vi.fn(),
    toggle: vi.fn(),
    setExpanded: vi.fn(),
    showMore: vi.fn(),
    errorsOnly: false,
    setErrorsOnly: vi.fn(),
    query: '',
    setQuery: vi.fn(),
    toggleAll: vi.fn(),
    allCollapsed: false,
    view: 'output',
    setView: vi.fn(),
    context: { runFinished: true, runStatus: 'succeeded' },
    ...overrides,
  };
}

function mount(overrides: Partial<RunBodyProps> = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const props: RunBodyProps = {
    runId: '01980000-0000-7000-8000-00000000000a',
    tree: controller(),
    connections: [],
    ...overrides,
  };
  return render(
    <QueryClientProvider client={client}>
      <RunBody {...props} />
    </QueryClientProvider>,
  );
}

describe('RunBody’s approval slot', () => {
  it('renders the banner above the tree/detail split', () => {
    mount({ approval: <p>Refund 40?</p> });
    expect(screen.getByText('Refund 40?')).toBeTruthy();
    // The split is still there beneath it.
    expect(screen.getByText('gate')).toBeTruthy();
  });

  it('shows the ask even while the run’s steps are still loading', () => {
    // A run asking for a decision must never be hidden behind "Loading this
    // run…" — the ask is the reason the drawer was opened.
    mount({
      tree: controller({ root: null, rows: [], focused: null, loading: true }),
      approval: <p>Refund 40?</p>,
    });
    expect(screen.getByText('Loading this run…')).toBeTruthy();
    expect(screen.getByText('Refund 40?')).toBeTruthy();
  });

  it('shows the ask on a run whose steps could not be read', () => {
    mount({
      tree: controller({ root: null, rows: [], focused: null, failed: true }),
      approval: <p>Refund 40?</p>,
    });
    expect(screen.getByText(/Couldn’t load this run’s steps/)).toBeTruthy();
    expect(screen.getByText('Refund 40?')).toBeTruthy();
  });

  it('adds no frame at all when nothing is waiting', () => {
    // The split is still the body's own root — an empty slot must not cost the
    // drawer a wrapper, nor the two pixels of border that come with one.
    const { container } = mount();
    expect(container.firstElementChild!.className).not.toContain('flex-col');
  });
});

describe('RunBody’s failure slot', () => {
  it('renders the verdict above the split', () => {
    mount({ failure: <p>Your workflow hit an error.</p> });
    expect(screen.getByText('Your workflow hit an error.')).toBeTruthy();
    expect(screen.getByText('gate')).toBeTruthy();
  });

  /* The case the slot exists for. A run whose *steps* could not be read has
     nothing to draw a tree from — and the run record's own verdict is then the
     only thing on screen that can explain anything at all. */
  it('shows the verdict on a run whose steps could not be read', () => {
    mount({
      tree: controller({ root: null, rows: [], focused: null, failed: true }),
      failure: <p>Your workflow hit an error.</p>,
    });
    expect(screen.getByText(/Couldn’t load this run’s steps/)).toBeTruthy();
    expect(screen.getByText('Your workflow hit an error.')).toBeTruthy();
  });

  it('frames the run with no steps recorded, which is a failure shape', () => {
    // A run that failed before its first step wrote a row: the tree is empty
    // and the banner is the whole answer.
    mount({
      tree: controller({ root: null, rows: [], focused: null }),
      failure: <p>Your workflow hit an error.</p>,
    });
    expect(screen.getByText(/No steps have been recorded/)).toBeTruthy();
    expect(screen.getByText('Your workflow hit an error.')).toBeTruthy();
  });

  /* Mutually exclusive in the run model, not in this component — see the prop's
     own note. If both ever arrive, both must be readable rather than one
     silently winning. */
  it('stacks both banners when handed both', () => {
    mount({ approval: <p>Refund 40?</p>, failure: <p>Your workflow hit an error.</p> });
    expect(screen.getByText('Refund 40?')).toBeTruthy();
    expect(screen.getByText('Your workflow hit an error.')).toBeTruthy();
  });

  it('caps its own height so the tree keeps its room', () => {
    // A traceback is unbounded; the drawer is not. A banner that pushes the
    // tree off the bottom answers "whose fault" by hiding "where".
    const { container } = mount({ failure: <p>Your workflow hit an error.</p> });
    const strip = container.querySelector('.overflow-auto');
    expect(strip!.className).toContain('max-h-');
  });
});

/* B4 — §4.8's `Run details` fold, in expanded mode only. It rides a slot for
   the same reason the two banners do: the drawer does not fetch. */
describe('RunBody’s details slot', () => {
  it('renders the record below the split, not above it', () => {
    const { container } = mount({ details: <p>What it cost</p> });
    expect(screen.getByText('What it cost')).toBeTruthy();
    expect(screen.getByText('gate')).toBeTruthy();
    // Below: the fold is what you consult *after* the answer, so the tree and
    // the pane must be the things at the top of the drawer, not it.
    const frame = container.firstElementChild!;
    const positions = [...frame.children].map((child) => child.textContent ?? '');
    expect(positions[positions.length - 1]).toContain('What it cost');
  });

  it('still shows the record when the run’s steps could not be read', () => {
    // Bucket 4's argument, reused: "couldn't load this run's steps" is exactly
    // the case where the run record's own facts are all that is left.
    mount({
      tree: controller({ root: null, rows: [], focused: null, failed: true }),
      details: <p>What it cost</p>,
    });
    expect(screen.getByText(/Couldn’t load this run’s steps/)).toBeTruthy();
    expect(screen.getByText('What it cost')).toBeTruthy();
  });

  it('caps its own height so the split keeps its room', () => {
    const { container } = mount({ details: <p>What it cost</p> });
    // The frame's own last child, not the first `.overflow-auto` in the tree —
    // the detail pane has one of those and it is nearer the top of the DOM.
    const strip = container.firstElementChild!.lastElementChild!;
    expect(strip.className).toContain('max-h-');
    expect(strip.className).toContain('overflow-auto');
  });
});

/* §2.8 — the timeline, and D-B1's other half: a **run** fact belongs in the
   frame, not in a pane that answers about one row. */
describe('RunBody’s Steps | Timing toggle', () => {
  const STEP = {
    step_index: 0,
    node_id: 'gate',
    node_type: 'tamtree.approval',
    status: 'succeeded',
    output_ref: null,
    duration_ms: 40,
    error: null,
    tokens_in: 0,
    tokens_out: 0,
    cost_usd: 0,
    cost_source: null,
    model: null,
    provider: null,
    started_at: '2026-08-21T09:00:00.000Z',
    finished_at: '2026-08-21T09:00:00.040Z',
    iteration: null,
    items_in: null,
    items_out: null,
    ports: null,
    variables: null,
    logs: null,
  };

  it('is offered in expanded mode only', () => {
    const { unmount } = mount({ expanded: true, tree: controller({ steps: [STEP] }) });
    expect(screen.getByRole('button', { name: 'Timing' })).toBeTruthy();
    unmount();

    // Docked, the tree owns 366px of a 229px-tall body: there is no room for a
    // second thing to be looking at, and the toggle would be offering one.
    mount({ tree: controller({ steps: [STEP] }) });
    expect(screen.queryByRole('button', { name: 'Timing' })).toBeNull();
  });

  it('replaces the tree rather than crowding in beside it', () => {
    mount({ expanded: true, tree: controller({ steps: [STEP] }) });
    expect(screen.getByRole('tree')).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: 'Timing' }));
    expect(screen.getByTestId('run-timeline')).toBeTruthy();
    // Two regions, not three — the split is the whole layout argument.
    expect(screen.queryByRole('tree')).toBeNull();
    // And the pane goes on answering while the left side changes.
    expect(screen.getByText(/Pick any row in the tree/)).toBeTruthy();
  });

  it('labels a bar with the step’s own id, as the tree does', () => {
    mount({
      expanded: true,
      tree: controller({
        steps: [{ ...STEP, node_id: 'enrich.format' }],
      }),
    });
    fireEvent.click(screen.getByRole('button', { name: 'Timing' }));
    // `format`, not `enrich.format`: a bar named for its path beside a row
    // named for the step would read as two different steps.
    expect(screen.getByText('format')).toBeTruthy();
  });

  it('says which pass a bar belongs to, because the axis cannot', () => {
    /* Found in a browser. The tree tells passes apart by nesting them under
       `Pass 1`…`Pass 4`; a timeline is one flat axis, and without the pass a
       four-pass loop draws four bars all labelled `start` — leaving the reader
       no way to say which pass was the slow one, which is the single question a
       loop's timeline exists to answer. */
    mount({
      expanded: true,
      tree: controller({
        steps: [
          /* `iteration: null` on purpose — that is what the wire actually
             sends for these rows, S1 notwithstanding, so the pass has to come
             out of the path. */
          { ...STEP, node_id: 'revisions:0.start', iteration: null },
          { ...STEP, step_index: 1, node_id: 'revisions:1.start', iteration: null },
        ],
      }),
    });
    fireEvent.click(screen.getByRole('button', { name: 'Timing' }));
    expect(screen.getByText('start · pass 1')).toBeTruthy();
    expect(screen.getByText('start · pass 2')).toBeTruthy();
  });
});

describe('RunBody on a conversation run (C4)', () => {
  it('tells a crew run’s story in parts, not as an empty tree', () => {
    mount({
      tree: controller({ root: null, rows: [], focused: null }),
      conversation: true,
      traceEvents: [
        {
          seq: 1,
          member: null,
          iteration: 1,
          step_id: 'crew',
          created_at: '2026-11-04T01:44:00Z',
          event: 'think',
          payload: { summary: 'Split the market work.' },
        },
      ],
      failure: <p>This run failed due to an internal platform error</p>,
    });
    expect(screen.getByTestId('crew-run-body')).toBeTruthy();
    expect(screen.queryByText(/No steps have been recorded/)).toBeNull();
    // The run's verdict stays above it.
    expect(screen.getByText('This run failed due to an internal platform error')).toBeTruthy();
    expect(screen.getByText('Split the market work.')).toBeTruthy();
  });
});
