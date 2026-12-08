import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { RowActions, RowExpander, Table, TableFrame, TableSkeleton, Td, TdTitle, Th, Tr } from './data-table';

function table() {
  return render(
    <TableFrame>
      <Table>
        <thead>
          <Tr>
            <Th>Agent</Th>
            <Th numeric>Runs</Th>
          </Tr>
        </thead>
        <tbody>
          <Tr interactive>
            <TdTitle tone="danger">Invoice Reader</TdTitle>
            <Td numeric>3,410</Td>
          </Tr>
        </tbody>
      </Table>
    </TableFrame>,
  );
}

describe('DataTable', () => {
  /* The bug this exists for: the status edge was first drawn as a `::before`
     on the `<tr>`. A pseudo-element on a `display: table-row` box is laid out
     as an *anonymous table-cell*, so every real cell shifted one column right
     of its header — visible only in a browser, and invisible to a test that
     just checks the classes are present. Counting cells catches it. */
  it('draws the status edge without generating an extra column', () => {
    const { container } = table();
    expect(container.querySelectorAll('thead th')).toHaveLength(2);
    expect(container.querySelectorAll('tbody td')).toHaveLength(2);
    // The edge lives on the first cell, never on the row.
    expect(container.querySelector('tbody tr')?.className).not.toContain('before:');
    expect(screen.getByText('Invoice Reader').className).toContain('before:border-l-danger');
  });

  it('pads the toned cell by the edge width so it stays on the header grid', () => {
    table();
    // 16px of cell padding + the 3px the edge occupies, so the text starts on
    // the same grid as the untoned header above it.
    expect(screen.getByText('Invoice Reader').className).toContain('pl-[19px]');
  });

  it('right-aligns and tabularises numeric cells', () => {
    table();
    expect(screen.getByText('3,410').className).toContain('tabular-nums');
    expect(screen.getByText('Runs').className).toContain('text-right');
  });

  it('gives every header the micro-label treatment', () => {
    table();
    for (const h of ['Agent', 'Runs']) {
      expect(screen.getByText(h).className).toContain('uppercase');
    }
  });
});

/* RowActions exists for one line — stopPropagation. Without it, opening a
   row's overflow menu also fires the interactive row's onClick and navigates
   away from the row you were trying to act on. */
describe('RowActions', () => {
  it('stops a click in the actions cell from reaching the row', () => {
    const onRowClick = vi.fn();
    const onButtonClick = vi.fn();
    render(
      <Table>
        <tbody>
          <Tr interactive onClick={onRowClick}>
            <Td>Name</Td>
            <RowActions>
              <button type="button" onClick={onButtonClick}>
                Actions
              </button>
            </RowActions>
          </Tr>
        </tbody>
      </Table>,
    );

    fireEvent.click(screen.getByRole('button', { name: 'Actions' }));
    expect(onButtonClick).toHaveBeenCalledTimes(1);
    expect(onRowClick).not.toHaveBeenCalled();

    fireEvent.click(screen.getByText('Name'));
    expect(onRowClick).toHaveBeenCalledTimes(1);
  });
});

describe('density', () => {
  function dense() {
    return render(
      <Table dense>
        <thead>
          <Tr>
            <Th>Agent</Th>
          </Tr>
        </thead>
        <tbody>
          <Tr>
            <TdTitle tone="danger">Invoice Reader</TdTitle>
            <Td>3,410</Td>
          </Tr>
        </tbody>
      </Table>,
    );
  }

  /* Why this is a test and not just a class: the drawer's list and the run
     tree it shares a 300px panel with are written in different files, and the
     only thing keeping them at one type scale is that this table asks for the
     tree's. A `text-sm` creeping back onto a cell is exactly the drift that
     made the two halves of that drawer look like different products. */
  it('sets one scale for every cell from the table, not from the call site', () => {
    const { container } = dense();
    expect(container.querySelector('table')?.className).toContain('text-xs');
    expect(container.querySelector('table')?.className).not.toContain('text-sm');
    // 26px header, the run tree's own column head.
    expect(screen.getByText('Agent').className).toContain('h-[26px]');
    expect(container.querySelector('tbody td')?.className).toContain('py-1');
  });

  it('keeps the toned cell on the header grid at the dense gutter', () => {
    dense();
    // 12px of cell padding + the 3px the edge occupies — the dense answer to
    // the 19px above.
    expect(screen.getByText('Invoice Reader').className).toContain('pl-[15px]');
  });

  it('leaves a page-scale table alone', () => {
    const { container } = table();
    expect(container.querySelector('table')?.className).toContain('text-sm');
    expect(container.querySelector('tbody td')?.className).toContain('py-3');
    expect(screen.getByText('Invoice Reader').className).toContain('pl-[19px]');
  });
});

describe('TableSkeleton', () => {
  it('draws the shape of the table it stands in for', () => {
    const { container } = render(<TableSkeleton rows={3} columns={5} />);
    // A header strip plus one strip per row — the loading state has the height
    // the table will have, which is what stops the page reflowing on arrival.
    const strips = container.querySelectorAll('div.flex');
    expect(strips).toHaveLength(4);
    expect(strips[0]!.children).toHaveLength(5);
  });

  it('is hidden from assistive tech', () => {
    // The busy state comes from the page's own live region; a grid of empty
    // boxes read aloud is noise.
    const { container } = render(<TableSkeleton />);
    expect(container.firstElementChild?.getAttribute('aria-hidden')).toBe('true');
  });
});

describe('RowExpander', () => {
  it('toggles without firing the row click, and says whether it is open', () => {
    const onRow = vi.fn();
    const onToggle = vi.fn();
    render(
      <Table>
        <tbody>
          <Tr interactive onClick={onRow}>
            <Td>
              Parent
              <RowExpander expanded={false} label="Show the 2 turns" onToggle={onToggle} />
            </Td>
          </Tr>
        </tbody>
      </Table>,
    );
    const button = screen.getByRole('button', { name: 'Show the 2 turns' });
    expect(button.getAttribute('aria-expanded')).toBe('false');
    fireEvent.click(button);
    expect(onToggle).toHaveBeenCalledOnce();
    expect(onRow).not.toHaveBeenCalled();
  });
});
