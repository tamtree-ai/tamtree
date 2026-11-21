import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { StatStrip } from './stat-strip';
import { StatTile } from './stat-tile';

describe('StatStrip', () => {
  it('lays tiles out as one bordered row: 2×2 on a phone, one row from lg', () => {
    const { container } = render(
      <StatStrip>
        <div>a</div>
      </StatStrip>,
    );
    const grid = container.firstElementChild as HTMLElement;
    expect(grid.className).toContain('grid-cols-2');
    expect(grid.className).toContain('lg:grid-flow-col');
    expect(grid.className).toContain('border-line');
  });

  it('drops each tile’s own frame inside the strip', () => {
    render(
      <StatStrip>
        <StatTile label="Runs" value="42" detail="all time" />
      </StatStrip>,
    );
    const tile = screen.getByText('42').parentElement as HTMLElement;
    expect(tile.className).not.toContain('rounded');
    expect(tile.className).toContain('py-3');
    expect(screen.getByText('42').className).toContain('text-xl');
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
