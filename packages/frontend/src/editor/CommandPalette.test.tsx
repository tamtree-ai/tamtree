import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { CommandPalette, type Command } from './CommandPalette';

function commands(over: Partial<Command>[] = []): Command[] {
  const base: Command[] = [
    { id: 'add', group: 'Actions', label: 'Add a step', run: vi.fn() },
    { id: 'fit', group: 'Actions', label: 'Fit the whole workflow on screen', run: vi.fn() },
    { id: 'run', group: 'Actions', label: 'Test run', run: vi.fn() },
    {
      id: 'jump-trigger_1',
      group: 'Steps in this workflow',
      label: 'trigger_1',
      hint: 'Manual Trigger',
      run: vi.fn(),
    },
    {
      id: 'jump-set_2',
      group: 'Steps in this workflow',
      label: 'set_2',
      hint: 'Set Fields',
      run: vi.fn(),
    },
  ];
  return base.map((command) => ({ ...command, ...over.find((o) => o.id === command.id) }));
}

function renderPalette(props: Partial<Parameters<typeof CommandPalette>[0]> = {}) {
  const list = props.commands ?? commands();
  const onClose = vi.fn();
  const onSearchSteps = vi.fn();
  const result = render(
    <CommandPalette
      open
      onClose={onClose}
      commands={list}
      onSearchSteps={onSearchSteps}
      {...props}
    />,
  );
  return { ...result, list, onClose, onSearchSteps };
}

const dialog = () => screen.getByRole('dialog');
const search = () => screen.getByLabelText('Search commands');
const type = (value: string) => fireEvent.change(search(), { target: { value } });

describe('CommandPalette', () => {
  it('renders nothing until it is opened', () => {
    render(<CommandPalette open={false} onClose={vi.fn()} commands={commands()} />);
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('groups what it is given, in the order the groups first appear', () => {
    renderPalette();
    const headings = within(dialog())
      .getAllByRole('heading')
      .map((el) => el.textContent);
    expect(headings).toEqual(['Actions', 'Steps in this workflow']);
    // You open this to type, so typing must work without a click first.
    expect(document.activeElement).toBe(search());
  });

  describe('filtering', () => {
    it('matches the label', () => {
      renderPalette();
      type('fit');
      expect(within(dialog()).getByRole('button', { name: /Fit the whole/ })).toBeInTheDocument();
      expect(within(dialog()).queryByRole('button', { name: 'Test run' })).toBeNull();
    });

    /* "steps" should find the steps, and a step's type should find the step —
       people remember one or the other, rarely the id. */
    it('matches the group and the hint too', () => {
      renderPalette();
      type('steps in');
      expect(within(dialog()).getByRole('button', { name: /trigger_1/ })).toBeInTheDocument();
      type('set fields');
      expect(within(dialog()).getByRole('button', { name: /set_2/ })).toBeInTheDocument();
    });
  });

  describe('keyboard', () => {
    it('walks the flat list across group boundaries and runs on Enter', () => {
      const { list } = renderPalette();
      // Cursor starts on the first command; three downs lands on the first
      // *step*, which is in the next section.
      for (let i = 0; i < 3; i++) fireEvent.keyDown(dialog(), { key: 'ArrowDown' });
      fireEvent.keyDown(dialog(), { key: 'Enter' });
      expect(list[3].run).toHaveBeenCalled();
    });

    it('never runs off either end', () => {
      const { list } = renderPalette();
      for (let i = 0; i < 20; i++) fireEvent.keyDown(dialog(), { key: 'ArrowUp' });
      fireEvent.keyDown(dialog(), { key: 'Enter' });
      expect(list[0].run).toHaveBeenCalled();
    });

    /* Otherwise Enter fires whatever slid into the cursor's position two
       keystrokes ago. */
    it('resets the cursor when the visible set changes under it', () => {
      const { list } = renderPalette();
      fireEvent.keyDown(dialog(), { key: 'ArrowDown' });
      type('test run');
      fireEvent.keyDown(dialog(), { key: 'Enter' });
      expect(list[2].run).toHaveBeenCalled();
    });
  });

  describe('a command that cannot run right now', () => {
    const busy = () => commands([{ id: 'run', disabledReason: 'a run is already in flight' }]);

    /* Disabled with the reason, never hidden: a list that changes length as
       you work is one you stop trusting, and "why isn't Test run here?" has to
       have an answer on screen. */
    it('stays in the list, with the reason beside it', () => {
      renderPalette({ commands: busy() });
      const command = within(dialog()).getByRole('button', { name: /Test run/ });
      expect(command).toBeDisabled();
      expect(command).toHaveTextContent('a run is already in flight');
    });

    it('refuses to run, by click or by Enter', () => {
      const list = busy();
      const { onClose } = renderPalette({ commands: list });
      fireEvent.click(within(dialog()).getByRole('button', { name: /Test run/ }));
      for (let i = 0; i < 2; i++) fireEvent.keyDown(dialog(), { key: 'ArrowDown' });
      fireEvent.keyDown(dialog(), { key: 'Enter' });
      expect(list[2].run).not.toHaveBeenCalled();
      expect(onClose).not.toHaveBeenCalled();
    });
  });

  describe('when nothing matches', () => {
    /* The words were almost always a step name. Swallowing them means the
       palette punishes you for guessing, which is how people stop using it. */
    it('hands the query to the step picker on Enter', () => {
      const { onSearchSteps, onClose } = renderPalette();
      type('http request');
      expect(within(dialog()).getByText(/No command matches/)).toBeInTheDocument();
      fireEvent.keyDown(dialog(), { key: 'Enter' });
      expect(onSearchSteps).toHaveBeenCalledWith('http request');
      expect(onClose).toHaveBeenCalled();
    });

    it('offers no such escape when the caller supplied none', () => {
      renderPalette({ onSearchSteps: undefined });
      type('http request');
      expect(within(dialog()).queryByText(/press/i)).toBeNull();
      fireEvent.keyDown(dialog(), { key: 'Enter' }); // must not throw
    });
  });

  it('runs on click and closes', () => {
    const { list, onClose } = renderPalette();
    fireEvent.click(within(dialog()).getByRole('button', { name: /Fit the whole/ }));
    expect(list[1].run).toHaveBeenCalled();
    expect(onClose).toHaveBeenCalled();
  });

  /* `useFocusTrap` moves focus in but does not put it back, and a palette that
     leaves you focused on nothing has quietly cost you your place. */
  it('gives focus back to whatever had it', () => {
    const opener = document.createElement('button');
    document.body.appendChild(opener);
    opener.focus();

    const { rerender } = render(
      <CommandPalette open onClose={vi.fn()} commands={commands()} />,
    );
    expect(document.activeElement).not.toBe(opener);
    rerender(<CommandPalette open={false} onClose={vi.fn()} commands={commands()} />);
    expect(document.activeElement).toBe(opener);
    opener.remove();
  });
});

describe('CommandPalette — Search everywhere (search-box O3)', () => {
  const typeQuery = (value: string) =>
    fireEvent.change(screen.getByRole('searchbox', { name: 'Search commands' }), { target: { value } });

  it('adds a last row that hands the words to global search', () => {
    const onSearchEverywhere = vi.fn();
    const { onClose } = renderPalette({ onSearchEverywhere });
    expect(screen.queryByText(/Search everywhere/)).toBeNull(); // nothing typed yet
    typeQuery('set');
    const rows = within(dialog()).getAllByRole('button');
    expect(rows[rows.length - 1]).toHaveTextContent('Search everywhere for “set”');
    fireEvent.click(rows[rows.length - 1]);
    expect(onSearchEverywhere).toHaveBeenCalledWith('set');
    expect(onClose).toHaveBeenCalled();
  });

  it('⌘↵ searches everywhere even with a command highlighted', () => {
    const onSearchEverywhere = vi.fn();
    const { list } = renderPalette({ onSearchEverywhere });
    typeQuery('set');
    fireEvent.keyDown(dialog(), { key: 'Enter', metaKey: true });
    expect(onSearchEverywhere).toHaveBeenCalledWith('set');
    expect(list.find((c) => c.id === 'jump-set_2')!.run).not.toHaveBeenCalled();
  });

  it('with no matching command, Enter still goes to the step picker', () => {
    const onSearchEverywhere = vi.fn();
    const { onSearchSteps } = renderPalette({ onSearchEverywhere });
    typeQuery('invoice parser');
    fireEvent.keyDown(dialog(), { key: 'Enter' });
    expect(onSearchSteps).toHaveBeenCalledWith('invoice parser');
    expect(onSearchEverywhere).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: /Search everywhere for “invoice parser”/ }));
    expect(onSearchEverywhere).toHaveBeenCalledWith('invoice parser');
  });
});
