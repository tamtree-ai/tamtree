import { render, screen } from '@testing-library/react';
import { CircleCheck } from 'lucide-react';
import { describe, expect, it } from 'vitest';

import { Badge } from './badge';

describe('Badge', () => {
  it('is a quiet tint: sentence case as written, no outline, no caps (T8)', () => {
    render(<Badge tone="good">Passed</Badge>);
    const badge = screen.getByText('Passed');
    expect(badge.className).toContain('bg-good-soft');
    expect(badge.className).toContain('text-good-ink');
    expect(badge.className).not.toContain('uppercase');
    expect(badge.className).not.toMatch(/\bborder\b/);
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
