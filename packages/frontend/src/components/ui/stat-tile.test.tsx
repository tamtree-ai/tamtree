import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { StatTile } from './stat-tile';

describe('StatTile', () => {
  it('renders without a delta by default', () => {
    render(<StatTile label="Runs" value="42" detail="all time" />);
    expect(screen.getByText('42')).toBeInTheDocument();
    expect(screen.queryByText(/increase|decrease|no change/i)).not.toBeInTheDocument();
  });

  it.each([
    ['up', 'text-good-ink', 'increase'],
    ['down', 'text-danger-ink', 'decrease'],
    ['flat', 'text-ink-3', 'no change'],
  ] as const)('renders a %s delta with its tone class and screen-reader word', (direction, toneClass, word) => {
    render(
      <StatTile label="Spend" value="$12" detail="today" delta={{ label: '+4%', direction }} />,
    );
    const label = screen.getByText('+4%');
    expect(label.parentElement?.className).toContain(toneClass);
    expect(screen.getByText(`${word}:`, { exact: false })).toBeInTheDocument();
  });

  it('frames itself and sets its label in sentence case when standalone', () => {
    render(<StatTile label="Runs" value="42" detail="all time" />);
    expect(screen.getByText('42').parentElement?.className).toContain('rounded');
    expect(screen.getByText('Runs').className).not.toContain('uppercase');
  });
});
