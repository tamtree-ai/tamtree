import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { ListToolbar } from './list-toolbar';

describe('ListToolbar', () => {
  it('renders a labelled search box that reports changes', () => {
    const onChange = vi.fn();
    render(
      <ListToolbar
        search={{ value: '', onChange, placeholder: 'Search tools…', label: 'Search tools' }}
      />,
    );
    const input = screen.getByLabelText('Search tools');
    fireEvent.change(input, { target: { value: 'refund' } });
    expect(onChange).toHaveBeenCalledWith('refund');
  });

  it('renders children and trailing content', () => {
    render(
      <ListToolbar trailing={<button type="button">Sort</button>}>
        <button type="button">Filter</button>
      </ListToolbar>,
    );
    expect(screen.getByRole('button', { name: 'Filter' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Sort' })).toBeInTheDocument();
  });

  it('omits the search box entirely when none is given', () => {
    render(<ListToolbar>{null}</ListToolbar>);
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
  });
});
