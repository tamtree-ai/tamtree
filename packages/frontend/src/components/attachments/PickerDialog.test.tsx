import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  PickerDialog,
  type PickerAdapter,
  type PickerGroup,
  type PickerOption,
  type PickerResult,
} from './PickerDialog';
import { catalogPickerAdapter } from './catalog-picker';

const option = (id: string, name: string) => ({ id, name, detail: `${name} detail` });

function makeAdapter(
  over: {
    search?: (query: string) => Promise<PickerResult>;
    groups?: () => Promise<PickerGroup[]>;
    groupContents?: (id: string) => Promise<PickerResult>;
    browse?: () => Promise<PickerResult>;
  } = {},
): { adapter: PickerAdapter; calls: { search: string[]; group: string[] } } {
  const calls = { search: [] as string[], group: [] as string[] };
  const adapter: PickerAdapter = {
    noun: 'tool',
    search: (query) => ({
      queryKey: ['test', 'search', query],
      queryFn: () => {
        calls.search.push(query);
        return (
          over.search?.(query) ??
          Promise.resolve({ options: [option('t1', 'Look up orders')], total: 1 })
        );
      },
    }),
  };
  if (over.groups) {
    adapter.groups = () => ({ queryKey: ['test', 'groups'], queryFn: over.groups! });
    adapter.groupContents = (id) => ({
      queryKey: ['test', 'group', id],
      queryFn: () => {
        calls.group.push(id);
        return over.groupContents?.(id) ?? Promise.resolve({ options: [], total: 0 });
      },
    });
  }
  if (over.browse) {
    adapter.browse = () => ({ queryKey: ['test', 'browse'], queryFn: over.browse! });
  }
  return { adapter, calls };
}

function renderPicker(
  adapter: PickerAdapter,
  props: Partial<React.ComponentProps<typeof PickerDialog>> = {},
) {
  const onCommit = vi.fn();
  const onClose = vi.fn();
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <PickerDialog
        isOpen
        onClose={onClose}
        adapter={adapter}
        attached={[]}
        onCommit={onCommit}
        debounceMs={0}
        {...props}
      />
    </QueryClientProvider>,
  );
  return { onCommit, onClose };
}

describe('PickerDialog search', () => {
  it('waits for typing to settle before asking the server', async () => {
    vi.useFakeTimers();
    try {
      const { adapter, calls } = makeAdapter();
      const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
      render(
        <QueryClientProvider client={client}>
          <PickerDialog
            isOpen
            onClose={() => {}}
            adapter={adapter}
            attached={[]}
            onCommit={() => {}}
          />
        </QueryClientProvider>,
      );
      const box = screen.getByLabelText('Search tools');
      fireEvent.change(box, { target: { value: 'r' } });
      fireEvent.change(box, { target: { value: 're' } });
      fireEvent.change(box, { target: { value: 'ref' } });
      expect(calls.search).toEqual([]);

      await act(async () => {
        vi.advanceTimersByTime(250);
      });
      // One request for the settled value, not one per keystroke.
      expect(calls.search).toEqual(['ref']);
    } finally {
      vi.useRealTimers();
    }
  });

  it('says how many matches are off-page instead of silently capping', async () => {
    const { adapter } = makeAdapter({
      search: () =>
        Promise.resolve({
          options: Array.from({ length: 50 }, (_, i) => option(`t${i}`, `Tool ${i}`)),
          total: 612,
        }),
    });
    renderPicker(adapter);
    fireEvent.change(screen.getByLabelText('Search tools'), { target: { value: 'tool' } });
    expect(
      await screen.findByText(/Showing the first 50 of 612 — keep typing to narrow/),
    ).toBeTruthy();
  });

  it('reports an empty search in the user’s own words', async () => {
    const { adapter } = makeAdapter({ search: () => Promise.resolve({ options: [], total: 0 }) });
    renderPicker(adapter);
    fireEvent.change(screen.getByLabelText('Search tools'), { target: { value: 'zzz' } });
    expect(await screen.findByText('No tools match “zzz”.')).toBeTruthy();
  });
});

describe('PickerDialog browse mode', () => {
  const groups = () =>
    Promise.resolve([
      { id: 'm1', label: 'GitHub', detail: '15 tools' },
      { id: 'm2', label: 'Stripe', detail: '8 tools' },
    ]);

  it('lists one row per source and fetches a group’s tools only when expanded', async () => {
    const { adapter, calls } = makeAdapter({
      groups,
      groupContents: (id) =>
        Promise.resolve({ options: [option(`${id}-t1`, `${id} tool`)], total: 1 }),
    });
    renderPicker(adapter);

    expect(await screen.findByText('GitHub')).toBeTruthy();
    expect(screen.getByText('Stripe')).toBeTruthy();
    // Nothing inside any group has been fetched yet — that is the whole point.
    expect(calls.group).toEqual([]);

    fireEvent.click(screen.getByRole('button', { name: /GitHub/ }));
    expect(await screen.findByText('m1 tool')).toBeTruthy();
    expect(calls.group).toEqual(['m1']);
  });

  it('collapses the open group when another is expanded', async () => {
    const { adapter } = makeAdapter({
      groups,
      groupContents: (id) =>
        Promise.resolve({ options: [option(`${id}-t1`, `${id} tool`)], total: 1 }),
    });
    renderPicker(adapter);
    fireEvent.click(await screen.findByRole('button', { name: /GitHub/ }));
    expect(await screen.findByText('m1 tool')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: /Stripe/ }));
    expect(await screen.findByText('m2 tool')).toBeTruthy();
    expect(screen.queryByText('m1 tool')).toBeNull();
  });

  it('falls back to a flat list when the catalog has no groups', async () => {
    const { adapter } = makeAdapter({
      browse: () => Promise.resolve({ options: [option('k1', 'Help Center')], total: 1 }),
    });
    renderPicker(adapter);
    expect(await screen.findByText('Help Center')).toBeTruthy();
  });

  it('shows each source’s connection status, not just the broken ones', async () => {
    const { adapter } = makeAdapter({
      groups: () =>
        Promise.resolve([
          { id: 'm1', label: 'GitHub', status: { tone: 'good', label: 'Connected' } },
          { id: 'm2', label: 'Stripe', status: { tone: 'danger', label: 'Not connecting' } },
        ]),
    });
    renderPicker(adapter);
    expect(await screen.findByText('Connected')).toBeTruthy();
    expect(screen.getByText('Not connecting')).toBeTruthy();
  });
});

describe('PickerDialog staging', () => {
  const many = () =>
    Promise.resolve({
      options: [option('t1', 'Look up orders'), option('t2', 'Issue refunds')],
      total: 2,
    });

  beforeEach(() => vi.clearAllMocks());
  afterEach(() => vi.useRealTimers());

  it('commits every staged pick in one go', async () => {
    const { adapter } = makeAdapter({ browse: many });
    const { onCommit, onClose } = renderPicker(adapter);
    fireEvent.click(await screen.findByLabelText(/Look up orders/));
    fireEvent.click(screen.getByLabelText(/Issue refunds/));
    expect(screen.getByRole('button', { name: 'Add 2 tools' })).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: 'Add 2 tools' }));
    // Whole options, not ids: the caller has to name a brand-new row before the
    // next load brings its server summary.
    expect(onCommit).toHaveBeenCalledWith([
      expect.objectContaining({ id: 't1', name: 'Look up orders' }),
      expect.objectContaining({ id: 't2', name: 'Issue refunds' }),
    ]);
    expect(onClose).toHaveBeenCalled();
  });

  it('stages every visible option with "Select all", then unstages with "Clear all"', async () => {
    const { adapter } = makeAdapter({ browse: many });
    renderPicker(adapter);
    await screen.findByLabelText(/Look up orders/);

    fireEvent.click(screen.getByRole('button', { name: 'Select all 2' }));
    expect((screen.getByLabelText(/Look up orders/) as HTMLInputElement).checked).toBe(true);
    expect((screen.getByLabelText(/Issue refunds/) as HTMLInputElement).checked).toBe(true);
    expect(screen.getByRole('button', { name: 'Add 2 tools' })).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: 'Clear all' }));
    expect((screen.getByLabelText(/Look up orders/) as HTMLInputElement).checked).toBe(false);
    expect((screen.getByLabelText(/Issue refunds/) as HTMLInputElement).checked).toBe(false);
  });

  it('leaves an already-attached item out of "Select all" — it is already staged as far as the count is concerned', async () => {
    const { adapter } = makeAdapter({ browse: many });
    renderPicker(adapter, { attached: ['t1'] });
    await screen.findByLabelText(/Look up orders/);

    // Only one of the two rows is actually selectable, so there is nothing to
    // bulk-toggle and the control does not render.
    expect(screen.queryByRole('button', { name: /Select all/ })).toBeNull();
  });

  it('uses the singular noun for a single pick and cannot commit nothing', async () => {
    const { adapter } = makeAdapter({ browse: many });
    const { onCommit } = renderPicker(adapter);
    const add = screen.getByRole('button', { name: 'Add tools' }) as HTMLButtonElement;
    expect(add.disabled).toBe(true);
    fireEvent.click(add);
    expect(onCommit).not.toHaveBeenCalled();

    fireEvent.click(await screen.findByLabelText(/Issue refunds/));
    expect(screen.getByRole('button', { name: 'Add 1 tool' })).toBeTruthy();
  });

  it('throws staging away on Cancel', async () => {
    const { adapter } = makeAdapter({ browse: many });
    const { onCommit, onClose } = renderPicker(adapter);
    fireEvent.click(await screen.findByLabelText(/Look up orders/));
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(onClose).toHaveBeenCalled();
    expect(onCommit).not.toHaveBeenCalled();
  });

  it('locks an already-attached item instead of offering it twice', async () => {
    const { adapter } = makeAdapter({ browse: many });
    renderPicker(adapter, { attached: ['t1'] });
    const attachedBox = (await screen.findByLabelText(/Look up orders/)) as HTMLInputElement;
    expect(attachedBox.checked).toBe(true);
    expect(attachedBox.disabled).toBe(true);
    expect(screen.getByText(/Already attached/)).toBeTruthy();
  });

  it('disables an unattachable item with its reason (IA4)', async () => {
    const { adapter } = makeAdapter({
      browse: () =>
        Promise.resolve({
          options: [
            { id: 's1', name: 'Leaky skill', disabledReason: 'Quarantined — cannot be attached' },
          ],
          total: 1,
        }),
    });
    renderPicker(adapter);
    const box = (await screen.findByLabelText(/Leaky skill/)) as HTMLInputElement;
    expect(box.disabled).toBe(true);
    expect(screen.getByText(/Quarantined — cannot be attached/)).toBeTruthy();
  });

  it('walks the rows with the arrow keys', async () => {
    const { adapter } = makeAdapter({ browse: many });
    renderPicker(adapter);
    const first = (await screen.findByLabelText(/Look up orders/)) as HTMLInputElement;
    const second = screen.getByLabelText(/Issue refunds/) as HTMLInputElement;
    const list = screen.getByRole('group', { name: 'Available tools' });

    fireEvent.keyDown(list, { key: 'ArrowDown' });
    expect(document.activeElement).toBe(first);
    fireEvent.keyDown(list, { key: 'ArrowDown' });
    expect(document.activeElement).toBe(second);
    // Wraps, so the keyboard never dead-ends at the last row.
    fireEvent.keyDown(list, { key: 'ArrowDown' });
    expect(document.activeElement).toBe(first);
    fireEvent.keyDown(list, { key: 'ArrowUp' });
    expect(document.activeElement).toBe(second);
  });

  it('starts clean on each open — nothing stages across visits', async () => {
    const { adapter } = makeAdapter({ browse: many });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const onCommit = vi.fn();
    const view = (open: boolean) => (
      <QueryClientProvider client={client}>
        <PickerDialog
          isOpen={open}
          onClose={() => {}}
          adapter={adapter}
          attached={[]}
          onCommit={onCommit}
          debounceMs={0}
        />
      </QueryClientProvider>
    );
    const { rerender } = render(view(true));
    fireEvent.click(await screen.findByLabelText(/Look up orders/));
    expect(screen.getByRole('button', { name: 'Add 1 tool' })).toBeTruthy();

    rerender(view(false));
    rerender(view(true));
    await waitFor(() =>
      expect((screen.getByRole('button', { name: 'Add tools' }) as HTMLButtonElement).disabled).toBe(
        true,
      ),
    );
  });
});

describe('PickerDialog whole-group attach (task 7.10)', () => {
  const groupOption = (id: string, name: string, over: Partial<PickerOption> = {}) => ({
    ...option(id, name),
    groupId: 'm1',
    ...over,
  });

  const groupsWithTotal = () =>
    Promise.resolve([{ id: 'm1', label: 'GitHub', detail: '2 tools', total: 2 }]);

  it('stages every attachable tool in an expanded group via the header checkbox', async () => {
    const { adapter } = makeAdapter({
      groups: groupsWithTotal,
      groupContents: () =>
        Promise.resolve({
          options: [groupOption('t1', 'Look up orders'), groupOption('t2', 'Issue refunds')],
          total: 2,
        }),
    });
    renderPicker(adapter);
    fireEvent.click(await screen.findByRole('button', { name: /GitHub/ }));
    await screen.findByLabelText(/Look up orders/);

    fireEvent.click(screen.getByLabelText('Select all GitHub tools'));

    await waitFor(() => {
      expect((screen.getByLabelText(/Look up orders/) as HTMLInputElement).checked).toBe(true);
      expect((screen.getByLabelText(/Issue refunds/) as HTMLInputElement).checked).toBe(true);
    });
    expect(screen.getByRole('button', { name: 'Add 2 tools' })).toBeTruthy();
  });

  it('fetches a collapsed group before staging it', async () => {
    const { adapter, calls } = makeAdapter({
      groups: groupsWithTotal,
      groupContents: () =>
        Promise.resolve({
          options: [groupOption('t1', 'Look up orders'), groupOption('t2', 'Issue refunds')],
          total: 2,
        }),
    });
    renderPicker(adapter);
    await screen.findByText('GitHub');
    expect(calls.group).toEqual([]);

    fireEvent.click(screen.getByLabelText('Select all GitHub tools'));

    await waitFor(() => expect(calls.group).toEqual(['m1']));
    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Add 2 tools' })).toBeTruthy(),
    );
  });

  it('excludes an unattachable row from the group select-all and its header count', async () => {
    const { adapter } = makeAdapter({
      groups: groupsWithTotal,
      groupContents: () =>
        Promise.resolve({
          options: [
            groupOption('t1', 'Look up orders'),
            groupOption('t2', 'Quarantined tool', { disabledReason: 'Quarantined — cannot be attached' }),
          ],
          total: 2,
        }),
    });
    renderPicker(adapter);
    await screen.findByText('GitHub');

    // Group stays collapsed — the select-all fetches without expanding it, so
    // assert through the always-visible header count and footer, not rows.
    fireEvent.click(screen.getByLabelText('Select all GitHub tools'));

    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Add 1 tool' })).toBeTruthy(),
    );
    // Only one of the two is attachable, so the header can never claim "2 of 2".
    expect(await screen.findByText('1 of 2 added')).toBeTruthy();
  });

  it('tracks the header count live as individual rows are staged', async () => {
    const { adapter } = makeAdapter({
      groups: groupsWithTotal,
      groupContents: () =>
        Promise.resolve({
          options: [groupOption('t1', 'Look up orders'), groupOption('t2', 'Issue refunds')],
          total: 2,
        }),
    });
    renderPicker(adapter);
    fireEvent.click(await screen.findByRole('button', { name: /GitHub/ }));
    await screen.findByLabelText(/Look up orders/);
    expect(screen.getByText('0 of 2 added')).toBeTruthy();

    fireEvent.click(screen.getByLabelText(/Look up orders/));
    expect(await screen.findByText('1 of 2 added')).toBeTruthy();
  });

  it('shows indeterminate on a partial selection, checked once everything is staged', async () => {
    const { adapter } = makeAdapter({
      groups: groupsWithTotal,
      groupContents: () =>
        Promise.resolve({
          options: [groupOption('t1', 'Look up orders'), groupOption('t2', 'Issue refunds')],
          total: 2,
        }),
    });
    renderPicker(adapter);
    fireEvent.click(await screen.findByRole('button', { name: /GitHub/ }));
    await screen.findByLabelText(/Look up orders/);
    const headerBox = screen.getByLabelText('Select all GitHub tools') as HTMLInputElement;
    expect(headerBox.indeterminate).toBe(false);
    expect(headerBox.checked).toBe(false);

    fireEvent.click(screen.getByLabelText(/Look up orders/));
    await waitFor(() => expect(headerBox.indeterminate).toBe(true));
    expect(headerBox.checked).toBe(false);

    fireEvent.click(screen.getByLabelText(/Issue refunds/));
    await waitFor(() => expect(headerBox.checked).toBe(true));
    expect(headerBox.indeterminate).toBe(false);
  });

  it('unchecking the header unstages only that group’s tools', async () => {
    const { adapter } = makeAdapter({
      groups: () =>
        Promise.resolve([
          { id: 'm1', label: 'GitHub', detail: '2 tools', total: 2 },
          { id: 'm2', label: 'Stripe', detail: '1 tool', total: 1 },
        ]),
      groupContents: (id) =>
        id === 'm1'
          ? Promise.resolve({
              options: [groupOption('t1', 'Look up orders'), groupOption('t2', 'Issue refunds')],
              total: 2,
            })
          : Promise.resolve({
              options: [{ ...option('t3', 'Refund a charge'), groupId: 'm2' }],
              total: 1,
            }),
    });
    renderPicker(adapter);
    fireEvent.click(await screen.findByRole('button', { name: /GitHub/ }));
    await screen.findByLabelText(/Look up orders/);
    fireEvent.click(screen.getByLabelText('Select all GitHub tools'));
    await waitFor(() =>
      expect((screen.getByLabelText(/Look up orders/) as HTMLInputElement).checked).toBe(true),
    );

    fireEvent.click(screen.getByRole('button', { name: /Stripe/ }));
    fireEvent.click(await screen.findByLabelText(/Refund a charge/));
    expect(screen.getByRole('button', { name: 'Add 3 tools' })).toBeTruthy();

    // GitHub is now collapsed (Stripe took the single expand slot) — the
    // header checkbox still works on a collapsed group, per its own click path.
    fireEvent.click(screen.getByLabelText('Select all GitHub tools'));
    // Stripe's manually-staged pick survives the GitHub group's own uncheck.
    await waitFor(() => expect(screen.getByRole('button', { name: 'Add 1 tool' })).toBeTruthy());
  });
});

describe('PickerDialog auto-stage / auto-expand (task 2.4)', () => {
  it('stages a newly created item from autoStageOption without committing it', async () => {
    const { adapter } = makeAdapter({
      browse: () => Promise.resolve({ options: [option('new-1', 'Just created')], total: 1 }),
    });
    const { onCommit } = renderPicker(adapter, {
      autoStageOption: { id: 'new-1', name: 'Just created' },
    });

    const checkbox = (await screen.findByLabelText(/Just created/)) as HTMLInputElement;
    expect(checkbox.checked).toBe(true);
    expect(screen.getByRole('button', { name: 'Add 1 tool' })).toBeTruthy();
    expect(onCommit).not.toHaveBeenCalled();
  });

  it('re-passing the same autoStageOption id does not duplicate the staged pick', async () => {
    const { adapter } = makeAdapter({
      browse: () => Promise.resolve({ options: [option('new-1', 'Just created')], total: 1 }),
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const onCommit = vi.fn();
    const view = (opt: { id: string; name: string }) => (
      <QueryClientProvider client={client}>
        <PickerDialog
          isOpen
          onClose={() => {}}
          adapter={adapter}
          attached={[]}
          onCommit={onCommit}
          debounceMs={0}
          autoStageOption={opt}
        />
      </QueryClientProvider>
    );
    const { rerender } = render(view({ id: 'new-1', name: 'Just created' }));
    await screen.findByRole('button', { name: 'Add 1 tool' });
    rerender(view({ id: 'new-1', name: 'Just created' }));
    expect(screen.getByRole('button', { name: 'Add 1 tool' })).toBeTruthy();
  });

  it('auto-expands the group named by autoExpandGroupId in browse mode', async () => {
    const { adapter, calls } = makeAdapter({
      groups: () =>
        Promise.resolve([
          { id: 'm1', label: 'GitHub', detail: '15 tools' },
          { id: 'm2', label: 'Just connected', detail: '3 tools' },
        ]),
      groupContents: (id) =>
        Promise.resolve({ options: [option(`${id}-t1`, `${id} tool`)], total: 1 }),
    });
    renderPicker(adapter, { autoExpandGroupId: 'm2' });

    expect(await screen.findByText('m2 tool')).toBeTruthy();
    expect(calls.group).toEqual(['m2']);
  });

  it('re-expands the same group on a second open — a caller (the attached list\'s own "Add" shortcut) can name the same group twice in a row', async () => {
    const { adapter, calls } = makeAdapter({
      groups: () =>
        Promise.resolve([
          { id: 'm1', label: 'GitHub', detail: '15 tools' },
          { id: 'm2', label: 'Stripe', detail: '8 tools' },
        ]),
      groupContents: (id) =>
        Promise.resolve({ options: [option(`${id}-t1`, `${id} tool`)], total: 1 }),
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const view = (open: boolean) => (
      <QueryClientProvider client={client}>
        <PickerDialog
          isOpen={open}
          onClose={() => {}}
          adapter={adapter}
          attached={[]}
          onCommit={() => {}}
          debounceMs={0}
          autoExpandGroupId="m1"
        />
      </QueryClientProvider>
    );
    const { rerender } = render(view(true));
    expect(await screen.findByText('m1 tool')).toBeTruthy();

    // Close, then reopen with the *same* autoExpandGroupId — the prop never
    // changes identity, only isOpen does.
    rerender(view(false));
    rerender(view(true));
    expect(await screen.findByText('m1 tool')).toBeTruthy();
    expect(calls.group).toEqual(['m1', 'm1']);
  });
});

describe('PickerDialog row identity (CE12, UXJ-F-019)', () => {
  // The G3 journey's "Add skills" dialog: seven workspace skills, one ticked,
  // and the wrong one attached. Driven through the adapter the skills dialog
  // actually uses, with the catalog in the server's order (by name).
  const SKILLS = [
    'Billing FAQ',
    'Escalation playbook',
    'G3 handle-refund-requests',
    'Order lookup',
    'Returns label',
    'Shipping delays',
    'Tone check',
  ].map((name, index) => ({ id: `sv-${index + 1}`, name, detail: 'v1' }));

  const rowNames = () =>
    Array.from(document.querySelectorAll('[data-picker-option-name]')).map((node) => node.textContent);
  const checkedNames = () =>
    Array.from(document.querySelectorAll<HTMLInputElement>('[data-picker-option]'))
      .filter((box) => box.checked)
      .map((box) => box.closest('label')?.querySelector('[data-picker-option-name]')?.textContent);

  function view(options: PickerOption[], onCommit = vi.fn()) {
    return (
      <PickerDialog
        isOpen
        onClose={() => {}}
        adapter={catalogPickerAdapter({ noun: 'skill', keyPrefix: 'skills', options })}
        attached={[]}
        onCommit={onCommit}
        debounceMs={0}
      />
    );
  }

  it('ticking a row selects that id only, keeps every row where it was, and names the pick', async () => {
    const onCommit = vi.fn();
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { rerender } = render(
      <QueryClientProvider client={client}>{view(SKILLS, onCommit)}</QueryClientProvider>,
    );
    await screen.findByLabelText(/G3 handle-refund-requests/);
    const before = rowNames();

    fireEvent.click(screen.getByLabelText(/G3 handle-refund-requests/));
    expect(rowNames()).toEqual(before);
    expect(checkedNames()).toEqual(['G3 handle-refund-requests']);
    expect(screen.getByText('Adding: G3 handle-refund-requests')).toBeTruthy();

    // The parent re-renders with a refetched catalog — new objects, same ids
    // (a window-focus refetch). The pick follows the id, not the position.
    rerender(
      <QueryClientProvider client={client}>
        {view(
          SKILLS.map((skill) => ({ ...skill })),
          onCommit,
        )}
      </QueryClientProvider>,
    );
    expect(rowNames()).toEqual(before);
    expect(checkedNames()).toEqual(['G3 handle-refund-requests']);

    fireEvent.click(screen.getByRole('button', { name: 'Add 1 skill' }));
    expect(onCommit).toHaveBeenCalledWith([expect.objectContaining({ id: 'sv-3' })]);
  });

  it('lays the selection line out before anything is ticked, so the first tick moves nothing', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(<QueryClientProvider client={client}>{view(SKILLS)}</QueryClientProvider>);
    await screen.findByLabelText(/Billing FAQ/);
    const line = document.querySelector('[aria-live="polite"]');
    expect(line).toBeTruthy();
    expect(line?.textContent).toBe('');
  });
});
