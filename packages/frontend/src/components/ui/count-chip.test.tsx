import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { CountChip } from './count-chip';

describe('CountChip', () => {
  it('renders whatever label the caller passes, singular or plural', () => {
    render(<CountChip count={1} label="tool" />);
    expect(screen.getByText('tool')).toBeInTheDocument();
    expect(screen.getByText('1')).toBeInTheDocument();
  });

  it('does not pluralise on its own', () => {
    render(<CountChip count={9} label="tools" />);
    expect(screen.getByText('tools')).toBeInTheDocument();
  });

  it('tones warning distinctly from neutral', () => {
    const { container: neutral } = render(<CountChip count={2} label="needs review" />);
    const { container: warning } = render(
      <CountChip count={2} label="needs review" tone="warning" />,
    );
    expect(neutral.firstElementChild?.className).toContain('bg-nested');
    expect(warning.firstElementChild?.className).toContain('bg-warning-soft');
  });
});
