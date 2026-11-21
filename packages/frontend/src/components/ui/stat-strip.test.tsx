import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { StatStrip } from './stat-strip';

describe('StatStrip', () => {
  it('lays out children in the responsive grid', () => {
    const { container } = render(
      <StatStrip>
        <div>a</div>
      </StatStrip>,
    );
    const grid = container.firstElementChild as HTMLElement;
    expect(grid.className).toContain('sm:grid-cols-2');
    expect(grid.className).toContain('lg:grid-cols-4');
  });

  it('renders an items array in place of children', () => {
    render(<StatStrip items={[<span key="x">only item</span>]} />);
    expect(screen.getByText('only item')).toBeInTheDocument();
  });

  it('keeps the bare grid (and its className) when nothing failed', () => {
    const { container } = render(<StatStrip className="mt-6">a</StatStrip>);
    const grid = container.firstElementChild as HTMLElement;
    expect(grid.className).toContain('mt-6');
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('says a failed load once, under the row, with a single Retry', () => {
    const onRetry = vi.fn();
    const { container } = render(
      <StatStrip className="mt-6" error={{ onRetry }}>
        <div>—</div>
        <div>—</div>
      </StatStrip>,
    );
    expect((container.firstElementChild as HTMLElement).className).toBe('mt-6');
    expect(screen.getByRole('alert').textContent).toContain('Couldn’t load these numbers.');
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }));
    expect(onRetry).toHaveBeenCalledOnce();
  });
});
