import { render, screen } from '@testing-library/react';
import { CircleCheck } from 'lucide-react';
import { describe, expect, it } from 'vitest';

import { Badge } from './badge';

describe('Badge', () => {
  it('is a quiet tint: sentence case as written, a faint hairline, no caps (T8)', () => {
    render(<Badge tone="good">Passed</Badge>);
    const badge = screen.getByText('Passed');
    expect(badge.className).toContain('bg-good-soft');
    expect(badge.className).toContain('text-good-ink');
    expect(badge.className).not.toContain('uppercase');
    // Faint, not full-ink: the outline keeps a 4-6% tint visible on the band.
    expect(badge.className).toContain('border-current/25');
  });

  it('takes an optional leading icon, hidden from assistive tech', () => {
    const { container } = render(
      <Badge tone="good" icon={CircleCheck}>
        Passed
      </Badge>,
    );
    const svg = container.querySelector('svg');
    expect(svg).not.toBeNull();
    expect(svg?.getAttribute('aria-hidden')).toBe('true');
    expect(container.textContent).toBe('Passed');
  });
});
