import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { Checkbox } from './checkbox';

describe('Checkbox', () => {
  it('is a real checkbox, so Space toggles it without any code', () => {
    const onChange = vi.fn();
    render(<Checkbox label="I understand" checked={false} onChange={onChange} />);
    const box = screen.getByRole('checkbox', { name: /I understand/ });
    expect(box).toHaveAttribute('type', 'checkbox');
    fireEvent.click(box);
    expect(onChange).toHaveBeenCalled();
  });

  it('carries indeterminate as a property, which JSX cannot set', () => {
    render(<Checkbox aria-label="Select all" indeterminate checked={false} onChange={() => {}} />);
    expect((screen.getByRole('checkbox') as HTMLInputElement).indeterminate).toBe(true);
  });

  it('clears indeterminate when it goes away', () => {
    const { rerender } = render(
      <Checkbox aria-label="Select all" indeterminate checked={false} onChange={() => {}} />,
    );
    rerender(<Checkbox aria-label="Select all" checked onChange={() => {}} />);
    expect((screen.getByRole('checkbox') as HTMLInputElement).indeterminate).toBe(false);
  });

  it('renders the bare box when there is nothing to say about it', () => {
    render(<Checkbox aria-label="Select row" checked={false} onChange={() => {}} />);
    expect(screen.queryByRole('checkbox')?.closest('label')).toBeNull();
  });

  it('names the row in sentence case, not the shouting micro-label', () => {
    render(<Checkbox label="I understand" checked={false} onChange={() => {}} />);
    expect(screen.getByText('I understand').className).not.toContain('uppercase');
  });
});
