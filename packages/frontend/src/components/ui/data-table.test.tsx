import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { RowActions, Table, TableFrame, TableSkeleton, Td, TdTitle, Th, Tr } from './data-table';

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
