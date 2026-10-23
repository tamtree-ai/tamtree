import { fireEvent, render, screen } from '@testing-library/react';
import { useRef } from 'react';
import { describe, expect, it, vi } from 'vitest';

import { READ_ONLY_OK, useReadOnlyGuard } from './read-only';

function Body({ readOnly, onEdit }: { readOnly: boolean; onEdit: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useReadOnlyGuard(ref, readOnly);
  return (
    <div ref={ref}>
      <input aria-label="Name" defaultValue="Ada" />
      <button type="button" onClick={onEdit}>
        Add field
      </button>
      <button type="button" role="switch" aria-checked={false} onClick={onEdit}>
        Keep only set fields
      </button>
      <button type="button" aria-haspopup="menu" aria-expanded={false} onClick={onEdit}>
        More
      </button>
      <button type="button" aria-pressed={false} onClick={onEdit} {...READ_ONLY_OK}>
        JSON
      </button>
      <details>
        <summary>Error handling &amp; retries</summary>
        <p>Retries: 3</p>
      </details>
    </div>
  );
}

describe('useReadOnlyGuard', () => {
  it('keeps text readable but not editable', () => {
    render(<Body readOnly onEdit={vi.fn()} />);
    expect(screen.getByLabelText('Name')).toHaveAttribute('readonly');
  });

  it('refuses controls that would change a setting', () => {
    const onEdit = vi.fn();
    render(<Body readOnly onEdit={onEdit} />);
    fireEvent.click(screen.getByRole('button', { name: 'Add field' }));
    fireEvent.click(screen.getByRole('switch', { name: 'Keep only set fields' }));
    fireEvent.click(screen.getByRole('button', { name: 'More' }));
    expect(onEdit).not.toHaveBeenCalled();
  });

  it('lets view-only controls through — a view switch and a disclosure', () => {
    const onEdit = vi.fn();
    render(<Body readOnly onEdit={onEdit} />);
    fireEvent.click(screen.getByRole('button', { name: 'JSON' }));
    expect(onEdit).toHaveBeenCalledTimes(1);
    const summary = screen.getByText('Error handling & retries');
    fireEvent.click(summary);
    expect(summary.closest('details')).toHaveAttribute('open');
  });

  it('gives everything back when lifted', () => {
    const onEdit = vi.fn();
    const { rerender } = render(<Body readOnly onEdit={onEdit} />);
    rerender(<Body readOnly={false} onEdit={onEdit} />);
    expect(screen.getByLabelText('Name')).not.toHaveAttribute('readonly');
    fireEvent.click(screen.getByRole('button', { name: 'Add field' }));
    expect(onEdit).toHaveBeenCalledTimes(1);
  });
});
