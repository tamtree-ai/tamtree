import { fireEvent, render, screen } from '@testing-library/react';
import { LayoutGrid, List } from 'lucide-react';
import { describe, expect, it, vi } from 'vitest';

import { ViewToggle } from './view-toggle';

const OPTIONS = [
  { value: 'cards', label: 'Cards', icon: LayoutGrid },
  { value: 'table', label: 'Table', icon: List },
] as const;

describe('ViewToggle', () => {
  it('renders a radiogroup with the current value checked', () => {
    render(<ViewToggle value="cards" onChange={() => {}} options={[...OPTIONS]} />);
    expect(screen.getByRole('radiogroup')).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: 'Cards' })).toHaveAttribute('aria-checked', 'true');
    expect(screen.getByRole('radio', { name: 'Table' })).toHaveAttribute('aria-checked', 'false');
  });

  /* In a header cluster the toggle sits among labelled buttons, so it writes
     its labels out. The accessible name then comes from the visible text, and
     the aria-label that carried it in the icon-only variant comes off. */
  it('writes the labels out under withLabels, without a duplicate aria-label', () => {
    render(<ViewToggle value="cards" onChange={() => {}} options={[...OPTIONS]} withLabels />);
    const table = screen.getByRole('radio', { name: 'Table' });
    expect(table).toHaveTextContent('Table');
    expect(table).not.toHaveAttribute('aria-label');
    expect(screen.getByRole('radio', { name: 'Cards' })).toHaveAttribute('aria-checked', 'true');
  });

  it('keeps the icon-only variant labelled for assistive tech', () => {
    render(<ViewToggle value="cards" onChange={() => {}} options={[...OPTIONS]} />);
    expect(screen.getByRole('radio', { name: 'Table' })).toHaveAttribute('aria-label', 'Table');
  });

  it('reports the new value on click', () => {
    const onChange = vi.fn();
    render(<ViewToggle value="cards" onChange={onChange} options={[...OPTIONS]} />);
    fireEvent.click(screen.getByRole('radio', { name: 'Table' }));
    expect(onChange).toHaveBeenCalledWith('table');
  });
});
