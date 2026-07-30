import { render } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { Sparkline } from './sparkline';

describe('Sparkline', () => {
  it('renders nothing for an empty values array', () => {
    const { container } = render(<Sparkline values={[]} ariaLabel="empty" />);
    expect(container.firstChild).toBeNull();
  });

  it('renders nothing when every value is zero', () => {
    const { container } = render(<Sparkline values={[0, 0, 0]} ariaLabel="all zero" />);
    expect(container.firstChild).toBeNull();
  });

  it('renders one bar per value with an accessible label', () => {
    const { container } = render(<Sparkline values={[1, 4, 2]} ariaLabel="3 runs over 3 days" />);
    const svg = container.querySelector('svg');
    expect(svg).toHaveAttribute('role', 'img');
    expect(svg).toHaveAttribute('aria-label', '3 runs over 3 days');
    expect(container.querySelectorAll('path')).toHaveLength(3);
  });

  it('renders the last bar at full opacity and the rest dimmed', () => {
    const { container } = render(<Sparkline values={[1, 4, 2]} ariaLabel="trend" />);
    const bars = container.querySelectorAll('path');
    expect(bars[0]).toHaveAttribute('opacity', '0.45');
    expect(bars[1]).toHaveAttribute('opacity', '0.45');
    expect(bars[2]).toHaveAttribute('opacity', '1');
  });

  it('carries a per-bar title with the formatted value', () => {
    const { container } = render(
      <Sparkline values={[1, 4]} ariaLabel="trend" formatValue={(v) => `${v} runs`} />,
    );
    const titles = container.querySelectorAll('path > title');
    expect(titles[0]).toHaveTextContent('1 runs');
    expect(titles[1]).toHaveTextContent('4 runs');
  });
});
