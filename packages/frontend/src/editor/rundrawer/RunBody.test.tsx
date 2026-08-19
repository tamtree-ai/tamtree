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
