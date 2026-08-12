import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { SortableTh } from './sortable-th';

describe('SortableTh', () => {
  it('calls back with its own key on click, whatever the current sort', () => {
    const onSort = vi.fn();
    render(
      <table>
        <thead>
          <tr>
            <SortableTh label="Cost" sortKey="cost" sort={null} onSort={onSort} />
          </tr>
        </thead>
      </table>,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Sort by Cost' }));
    expect(onSort).toHaveBeenCalledWith('cost');
  });

  it('reports its aria-sort state when active', () => {
    render(
      <table>
        <thead>
          <tr>
            <SortableTh
              label="Cost"
              sortKey="cost"
              sort={{ key: 'cost', direction: 'asc' }}
              onSort={vi.fn()}
            />
          </tr>
        </thead>
      </table>,
    );
    // `aria-sort` belongs on the header cell, not the button inside it — it is
    // only meaningful on an element with the columnheader role. It moved there
    // when SortableTh was rebuilt on the `Th` primitive.
    expect(screen.getByRole('columnheader')).toHaveAttribute('aria-sort', 'ascending');
  });

  it('reports no sort state for a column that is not the active one', () => {
    render(
      <table>
        <thead>
          <tr>
            <SortableTh
              label="Cost"
              sortKey="cost"
              sort={{ key: 'duration', direction: 'asc' }}
              onSort={vi.fn()}
            />
          </tr>
        </thead>
      </table>,
    );
    expect(screen.getByRole('columnheader')).toHaveAttribute('aria-sort', 'none');
  });
});
