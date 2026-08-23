import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { RunWorkspace } from './RunWorkspace';
import type { RunNode } from './run-tree';
import { visibleRows } from './tree-state';
import type { RunTreeController } from '../../../editor/rundrawer/useRunTree';
import {
  WORKSPACE_DETAIL_STOWED,
  WORKSPACE_TREE_STOWED,
} from './workspace-layout';

const ROOT: RunNode = {
  id: '',
  kind: 'run',
  label: 'Run #a1',
  path: '',
  status: 'succeeded',
  children: [
    { id: 'fetch', kind: 'step', label: 'fetch', path: 'fetch', stepId: 'fetch', status: 'succeeded' },
  ],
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

function mount(tree: RunTreeController = controller()) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return {
    ...render(
      <QueryClientProvider client={client}>
        <RunWorkspace runId="run-1" tree={tree} expanded={false} />
      </QueryClientProvider>,
    ),
    tree,
  };
}

const paneOf = (which: 'tree' | 'detail') =>
  document.querySelector(`[data-pane="${which}"]`) as HTMLElement;

describe('RunWorkspace — the narrow drill-down (§4.10)', () => {
  /* jsdom evaluates no container query, so what is asserted here is the state
     the query acts on: which pane carries the stow class. The threshold itself
     is a browser fact and was checked in one (see the phase's handover). */
  it('shows the list first, with the detail stowed behind it', () => {
    mount();
    expect(paneOf('tree').className).not.toContain(WORKSPACE_TREE_STOWED);
    expect(paneOf('detail').className).toContain(WORKSPACE_DETAIL_STOWED);
  });

  it('drills in when a step is picked, and comes back', () => {
    const { tree: controls } = mount();
    fireEvent.click(screen.getByTitle(/^fetch —/));
    expect(controls.select).toHaveBeenCalled();
    expect(paneOf('detail').className).not.toContain(WORKSPACE_DETAIL_STOWED);
    expect(paneOf('tree').className).toContain(WORKSPACE_TREE_STOWED);

    fireEvent.click(screen.getByRole('button', { name: 'Back to all steps' }));
    expect(paneOf('tree').className).not.toContain(WORKSPACE_TREE_STOWED);
    expect(paneOf('detail').className).toContain(WORKSPACE_DETAIL_STOWED);
  });

  it('gives the tree its search box, which the drawer does not get', () => {
    mount();
    expect(screen.getByRole('searchbox', { name: 'Find a step' })).toBeInTheDocument();
  });
});
