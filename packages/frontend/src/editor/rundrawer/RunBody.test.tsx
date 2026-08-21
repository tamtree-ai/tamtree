import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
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
