import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { FilterButton, FilterRow } from './filter-button';

describe('FilterButton', () => {
  it('wires the disclosure to the row it reveals', () => {
    render(<FilterButton open={false} onToggle={() => {}} count={0} controls="thing-filters" />);
    const button = screen.getByRole('button', { name: /Filters/ });
    expect(button).toHaveAttribute('aria-expanded', 'false');
    expect(button).toHaveAttribute('aria-controls', 'thing-filters');
  });

  /* The count is what stops a hidden active filter from looking like an empty
     result — it is the reason the button carries a badge at all. */
  it('shows the active count, and shows nothing at zero', () => {
    const { rerender } = render(
      <FilterButton open onToggle={() => {}} count={0} controls="f" />,
    );
    expect(screen.getByRole('button', { name: /Filters/ })).toHaveTextContent(/^Filters$/);

    rerender(<FilterButton open onToggle={() => {}} count={2} controls="f" />);
    expect(screen.getByRole('button', { name: /Filters/ })).toHaveTextContent('2');
  });

  it('toggles on click and reflects open in aria-expanded', () => {
    const onToggle = vi.fn();
    render(<FilterButton open onToggle={onToggle} count={1} controls="f" />);
    const button = screen.getByRole('button', { name: /Filters/ });
    expect(button).toHaveAttribute('aria-expanded', 'true');
    fireEvent.click(button);
    expect(onToggle).toHaveBeenCalledTimes(1);
  });
});

describe('FilterRow', () => {
  /* The row owns `open` rather than leaving a `{open && …}` at the call site,
     so the id that pairs it with the button cannot be written in one place and
     forgotten in the other. */
  it('renders nothing while closed, and carries the id when open', () => {
    const { container, rerender } = render(
      <FilterRow id="thing-filters" open={false}>
        <span>chip</span>
      </FilterRow>,
    );
    expect(container).toBeEmptyDOMElement();

    rerender(
      <FilterRow id="thing-filters" open>
        <span>chip</span>
      </FilterRow>,
    );
    expect(document.getElementById('thing-filters')).toBeInTheDocument();
    expect(screen.getByText('Filter by')).toBeInTheDocument();
    expect(screen.getByText('chip')).toBeInTheDocument();
  });

  it('offers Clear filters only when given an onClear', () => {
    const onClear = vi.fn();
    const { rerender } = render(
      <FilterRow id="f" open>
        <span>chip</span>
      </FilterRow>,
    );
    expect(screen.queryByRole('button', { name: 'Clear filters' })).not.toBeInTheDocument();

    rerender(
      <FilterRow id="f" open onClear={onClear}>
        <span>chip</span>
      </FilterRow>,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Clear filters' }));
    expect(onClear).toHaveBeenCalledTimes(1);
  });
});
