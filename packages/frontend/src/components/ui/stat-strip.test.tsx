import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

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
});
