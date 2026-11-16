import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { STEP_ROW } from '../StepRow';
import { RunTree, type RunTreeProps } from './RunTree';
import type { RunNode } from './run-tree';
import { visibleRows } from './tree-state';

function node(id: string, overrides: Partial<RunNode> = {}): RunNode {
  return { id, kind: 'step', label: id, path: id, status: 'succeeded', ...overrides };
}

const TREE: RunNode = node('', {
  kind: 'run',
  label: 'Run #a1',
  itemsOut: 5,
  children: [
    node('fetch', { stepId: 'fetch', itemsOut: 5, durationMs: 41 }),
    node('enrich', {
      kind: 'subrun',
      stepId: 'enrich',
      status: 'failed',
      children: [node('enrich.format', { status: 'failed', durationMs: 3 })],
    }),
    node('batch', {
      kind: 'loop',
      stepId: 'batch',
      children: [node('batch:0', { kind: 'iteration', label: 'Pass 1' })],
    }),
  ],
});

function mount(overrides: Partial<RunTreeProps> = {}, expanded: Record<string, boolean> = {}) {
  const props: RunTreeProps = {
    rows: visibleRows(TREE, { overrides: expanded }),
    focusedId: '',
    onSelect: vi.fn(),
    onToggle: vi.fn(),
    onSetExpanded: vi.fn(),
    onShowMore: vi.fn(),
    errorsOnly: false,
    onErrorsOnlyChange: vi.fn(),
    onToggleAll: vi.fn(),
    allCollapsed: false,
    runFinished: true,
    ...overrides,
  };
  return { ...render(<RunTree {...props} />), props };
}

describe('RunTree', () => {
  it('draws the run’s nesting as levels a screen reader can follow', () => {
    mount();
    const rows = screen.getAllByRole('treeitem');
    expect(rows.map((row) => row.getAttribute('aria-level'))).toEqual(['1', '2', '2', '3', '2']);
    // A group says whether it is open; a leaf says nothing, rather than
    // claiming to be a collapsed group with no children.
    expect(rows[1]).not.toHaveAttribute('aria-expanded');
    expect(rows[2]).toHaveAttribute('aria-expanded', 'true');
  });

  it('badges what a row is, and never reprints the step’s type', () => {
    mount();
    expect(screen.getByText('SUB-FLOW')).toBeInTheDocument();
    expect(screen.getByText('LOOP')).toBeInTheDocument();
  });

  it('prints an item count only where the number is final', () => {
    mount({
      rows: visibleRows(
        node('', {
          kind: 'run',
          label: 'Run',
          children: [
            node('done', { itemsOut: 2 }),
            node('going', { status: 'running', itemsOut: 1 }),
          ],
        }),
        { overrides: {} },
      ),
    });
    // Items then duration, on one line at the right, as a crew row prints its
    // numbers (run-view consistency).
    expect(screen.getByText(/^2 items( · |$)/)).toBeInTheDocument();
    expect(screen.queryByText(/^1 item( · |$)/)).toBeNull();
  });

  it('moves selection with Enter, and the canvas with it', () => {
    const { props } = mount();
    const row = screen.getByRole('treeitem', { name: /fetch/ });
    fireEvent.keyDown(row, { key: 'Enter' });
    expect(props.onSelect).toHaveBeenCalledWith(expect.objectContaining({ id: 'fetch' }));
  });

  it('expands a closed group with → and collapses an open one with ←', () => {
    const { props } = mount({}, { batch: false });
    // Rows in draw order: run, fetch, enrich, enrich.format, batch.
    const rows = screen.getAllByRole('treeitem');
    fireEvent.keyDown(rows[4], { key: 'ArrowRight' });
    expect(props.onSetExpanded).toHaveBeenCalledWith(
      expect.objectContaining({ id: 'batch' }),
      true,
    );

    fireEvent.keyDown(rows[2], { key: 'ArrowLeft' });
    expect(props.onSetExpanded).toHaveBeenCalledWith(
      expect.objectContaining({ id: 'enrich' }),
      false,
    );
  });

  it('walks rows with the arrow keys, one tab stop for the whole tree', () => {
    mount({ focusedId: '' });
    const rows = screen.getAllByRole('treeitem');
    // Roving tabindex: only the focused row is tabbable.
    expect(rows.filter((row) => row.getAttribute('tabindex') === '0')).toHaveLength(1);
    fireEvent.keyDown(rows[0], { key: 'ArrowDown' });
    expect(document.activeElement).toBe(rows[1]);
  });

  it('toggles a group by its twisty without selecting the row', () => {
    const { props } = mount();
    const subflow = screen.getAllByRole('treeitem')[2];
    // The twisty is the row's first child span, deliberately not a button —
    // a control inside every treeitem doubles the tab stops.
    fireEvent.click(subflow.querySelector('[data-twisty]') as HTMLElement);
    expect(props.onToggle).toHaveBeenCalledWith(expect.objectContaining({ id: 'enrich' }));
    expect(props.onSelect).not.toHaveBeenCalled();
  });

  it('offers Problems only in the toolbar rather than an overflow menu', () => {
    const { props } = mount({ errorsOnly: true });
    const filter = screen.getByRole('button', { name: 'Problems only' });
    expect(filter).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click(filter);
    expect(props.onErrorsOnlyChange).toHaveBeenCalledWith(false);
  });

  it('says how many rows a paged list is holding back', () => {
    const passes = Array.from({ length: 80 }, (_, index) =>
      node(`batch:${index}`, { kind: 'iteration', label: `Pass ${index + 1}` }),
    );
    const { props } = mount({
      rows: visibleRows(
        node('', { kind: 'run', label: 'Run', children: [node('batch', { kind: 'loop', children: passes })] }),
        { overrides: { batch: true } },
      ),
    });
    const more = screen.getByRole('treeitem', { name: /Show more/ });
    expect(within(more).getByText(/showing 50 of 80/)).toBeInTheDocument();
    fireEvent.click(more);
    expect(props.onShowMore).toHaveBeenCalledWith(expect.objectContaining({ id: 'batch' }));
  });

  it('says so plainly when the filter leaves nothing', () => {
    mount({ rows: [], errorsOnly: true });
    expect(screen.getByText('Nothing failed in this run.')).toBeInTheDocument();
  });

  /* A6: expanded mode buys width, and spends it on the four things a docked
     tree has to leave out. Docked shows only what fits, which is why none of
     these column headers exist there. */
  describe('plain language (§4.3)', () => {
    const NAMED: RunNode = {
      ...TREE,
      children: [
        node('fetch', {
          stepId: 'fetch',
          displayName: 'Fetch orders',
          description: 'Reads new orders from the store',
        }),
        node('enrich', { stepId: 'enrich', displayName: 'Enrich with AI' }),
      ],
    };

    it('prints the workflow’s word for a step, and keeps the id in the title', () => {
      mount({ rows: visibleRows(NAMED, { overrides: {} }) });

      const row = screen.getByText('Fetch orders').closest('[role="treeitem"]');
      expect(row).toBeTruthy();
      // The id is not thrown away by the rename — it is what a person greps a
      // log for, and the row is the only place it was left.
      expect(row?.getAttribute('title')).toContain('(fetch)');
      // A row whose name *is* its id says it once, not twice.
      const run = screen.getByText('Run #a1').closest('[role="treeitem"]');
      expect(run?.getAttribute('title')).not.toContain('(');
    });

    it('gives each row a second line only when asked, and never leaves it blank', () => {
      const { unmount } = mount({ rows: visibleRows(NAMED, { overrides: {} }) });
      // The drawer takes no subtitles: 366px beside a canvas that already names
      // every node.
      expect(screen.queryByText('Reads new orders from the store')).toBeNull();
      unmount();

      mount({ rows: visibleRows(NAMED, { overrides: {} }), subtitles: true });
      expect(screen.getByText('Reads new orders from the store')).toBeTruthy();
      // No description: the status, rather than an empty line that would make
      // the tree ragged.
      const enrich = screen.getByText('Enrich with AI').closest('[role="treeitem"]');
      expect(within(enrich as HTMLElement).getByText('Done')).toBeTruthy();
    });

    it('says what the step produced before what kind of step it is (W2)', () => {
      const PREVIEWED: RunNode = {
        ...NAMED,
        children: [
          node('fetch', {
            stepId: 'fetch',
            displayName: 'Fetch orders',
            description: 'Reads new orders from the store',
            outputPreview: 'order: A-17 · total: 42',
          }),
        ],
      };
      mount({ rows: visibleRows(PREVIEWED, { overrides: {} }), subtitles: true });
      const line = screen.getByText('order: A-17 · total: 42');
      // The whole preview on hover, since the row cuts it at its width.
      expect(line.getAttribute('title')).toBe('order: A-17 · total: 42');
      expect(screen.queryByText('Reads new orders from the store')).toBeNull();
    });

    /* **W3: one row, at one scale, whatever the mount.** This component had
       carried three type scales and three fixed heights for one list — 14px on
       the page, 13 expanded, 11 docked — with `text-xs` as the base and the
       larger sizes layered on as exceptions, so the surface with 38% of a page
       column to spend drew the densest rows in the product. What a caller
       chooses now is which *facts* a row prints (`subtitles`, `columns`), never
       how big it is, and this is what stops a fourth scale appearing. */
    it('draws one row at one scale, whichever content the caller asks for', () => {
      const measures = (['docked', 'subtitles', 'columns'] as const).map((mount_) => {
        const { unmount } = mount({
          rows: visibleRows(NAMED, { overrides: {} }),
          subtitles: mount_ === 'subtitles',
          columns: mount_ === 'columns',
        });
        const name = screen.getByText('Fetch orders');
        const row = name.closest('[role="treeitem"]') as HTMLElement;
        const measure = { name: name.className, row: row.className };
        unmount();
        return measure;
      });

      for (const measure of measures) {
        /* Run-view consistency: the row a crew's step list draws
           (`StepRow.tsx`), 13px on every mount. Content-derived height (D10):
           a floor, never an `h-[…]` clipping a second line. */
        for (const name of STEP_ROW.split(/\s+/).filter(Boolean)) {
          expect(measure.row.split(/\s+/)).toContain(name);
        }
        expect(measure.row).not.toMatch(/(^|\s)h-\[/);
        // The name takes the row's size; no mount may give it its own.
        expect(measure.name).not.toMatch(/\btext-(xs|sm|base)\b/);
      }
    });

    it('gives the subtitled row its second line, and the docked row none', () => {
      const { unmount } = mount({ rows: visibleRows(NAMED, { overrides: {} }) });
      const docked = screen.getByText('Fetch orders').closest('[role="treeitem"]');
      expect(within(docked as HTMLElement).queryByText('Reads new orders from the store')).toBeNull();
      unmount();

      mount({ rows: visibleRows(NAMED, { overrides: {} }), subtitles: true });
      const named = screen.getByText('Fetch orders').closest('[role="treeitem"]');
      expect(within(named as HTMLElement).getByText('Reads new orders from the store')).toBeTruthy();
    });

    it('gives a row that never ran the reason, not its own status twice', () => {
      // `node.description || status` was written before B8 had anywhere to draw
      // a never-ran row. On `/runs/:id` it now does, and such a row has no
      // description and no duration — so the fallback printed *Skipped* as the
      // second line, directly above *Skipped* in the status column.
      const branched: RunNode = node('', {
        kind: 'run',
        label: 'Run #a1',
        children: [
          node('gate', { stepId: 'gate', displayName: 'Gate' }),
          node('decline', {
            kind: 'never-ran',
            displayName: 'Decline',
            status: 'skipped',
            skippedBecause: ['Gate'],
          }),
        ],
      });
      mount({ rows: visibleRows(branched, { overrides: {} }), subtitles: true, columns: true });
      const row = screen.getByText('Decline').closest('[role="treeitem"]');
      expect(within(row as HTMLElement).getByText('Gate sent nothing this way')).toBeTruthy();
      // Once, in the column where a status belongs.
      expect(within(row as HTMLElement).getAllByText('Skipped')).toHaveLength(1);
    });
  });

  describe('expanded columns', () => {
    it('prints all four headers, and only when there is room for them', () => {
      const narrow = mount();
      expect(screen.queryByText('Items in → out')).toBeNull();
      narrow.unmount();

      mount({ columns: true });
      for (const header of ['Step', 'Status', 'Items in → out', 'Duration', 'Started']) {
        expect(screen.getByText(header)).toBeInTheDocument();
      }
    });

    /* Seconds, not milliseconds: the detail pane's transcript is where
       sub-second ordering is read. And a group with no row of its own has no
       start time, so it prints an em dash rather than borrowing a child's. */
    it('prints a start time to the second, and nothing where there is none', () => {
      mount(
        {
          columns: true,
          rows: visibleRows(
            node('', {
              kind: 'run',
              label: 'Run',
              children: [
                node('fetch', { startedAt: '2026-08-17T04:15:09.402Z' }),
                node('later', {}),
              ],
            }),
            { overrides: {} },
          ),
        },
      );
      const started = screen.getByText(/^\d{2}:\d{2}:\d{2}$/);
      expect(started).toBeInTheDocument();
      expect(started.textContent).not.toContain('.');
      expect(screen.getAllByText('—').length).toBeGreaterThan(0);
    });
  });
});

describe('RunTree — the run root says what the run did', () => {
  it('takes the run\u2019s own status, not the worst of its rows', () => {
    /* A parked run's rows are `running` at the gate and `succeeded` behind it,
       so the rollup says *Running* \u2014 which is what the browser showed two
       inches under a pane header reading "Waiting for you". No row is ever
       `awaiting_human`, and none is ever `cancelled`. */
    mount({ runFinished: false, runStatus: 'awaiting_human' });
    const root = screen.getAllByRole('treeitem')[0];
    expect(root).toHaveAttribute('data-status', 'awaiting_human');
    expect(root).toHaveAttribute('title', expect.stringContaining('Waiting for you'));
  });

  it('leaves every other row its own status', () => {
    mount({ runFinished: false, runStatus: 'awaiting_human' });
    const rows = screen.getAllByRole('treeitem');
    expect(rows[1]).toHaveAttribute('data-status', 'succeeded');
    expect(rows[2]).toHaveAttribute('data-status', 'failed');
  });
});

describe('RunTree — finding things in a long run (§4.9)', () => {
  it('draws the search box only where the caller has room for it', () => {
    mount();
    expect(screen.queryByRole('searchbox', { name: 'Find a step' })).toBeNull();
    mount({ searchable: true });
    expect(screen.getByRole('searchbox', { name: 'Find a step' })).toBeInTheDocument();
  });

  it('reports every keystroke to the caller, which owns the rows', () => {
    const onQueryChange = vi.fn();
    mount({ searchable: true, onQueryChange });
    fireEvent.change(screen.getByRole('searchbox', { name: 'Find a step' }), {
      target: { value: 'enr' },
    });
    expect(onQueryChange).toHaveBeenCalledWith('enr');
  });

  it('says what found nothing — under the root row, which never goes away', () => {
    /* The browser's finding: `visibleRows` always draws the run root, so a
       filter matching nothing leaves **one** row, never zero. Keyed on zero,
       both of these sentences were unreachable — *Problems only* over a run
       that failed nowhere emptied the tree in silence. Built from the real
       walk rather than a hand-made `rows: []`, so the test cannot pass over a
       state the app never reaches. */
    mount({
      searchable: true,
      query: 'nothing',
      rows: visibleRows(TREE, { overrides: {}, query: 'nothing' }),
    });
    expect(screen.getByText('No step matches “nothing”.')).toBeInTheDocument();

    const noFailures: RunNode = node('', {
      kind: 'run',
      label: 'Run #a1',
      children: [node('fetch')],
    });
    mount({ errorsOnly: true, rows: visibleRows(noFailures, { overrides: {}, errorsOnly: true }) });
    expect(screen.getByText('Nothing failed in this run.')).toBeInTheDocument();
  });

  it('keeps a tab stop when a filter hides the focused row', () => {
    // The bug this is here for: `tabIndex` keyed on focus alone put every row
    // at -1 the moment a search narrowed the tree past the focused one, and
    // the tree left the tab order with the results still on screen.
    mount({
      searchable: true,
      query: 'format',
      focusedId: 'fetch',
      rows: visibleRows(TREE, { overrides: {}, query: 'format' }),
    });
    const rows = screen.getAllByRole('treeitem');
    expect(rows.filter((row) => row.getAttribute('tabindex') === '0')).toHaveLength(1);
    expect(rows[0]).toHaveAttribute('tabindex', '0');
  });

  it('still gives the tab stop to the focused row when it survives the filter', () => {
    mount({
      searchable: true,
      query: 'format',
      focusedId: 'enrich.format',
      rows: visibleRows(TREE, { overrides: {}, query: 'format' }),
    });
    const stops = screen
      .getAllByRole('treeitem')
      .filter((row) => row.getAttribute('tabindex') === '0');
    expect(stops).toHaveLength(1);
    expect(within(stops[0]).getByText('enrich.format')).toBeInTheDocument();
  });
});
