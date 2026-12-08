import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { Label } from './label';
import { SwitchRow } from './switch';

describe('SwitchRow', () => {
  it('names the row in sentence case — the switch is the thing, not a caption', () => {
    // `Label`'s default is the 11px uppercase micro-label, correct for a field
    // label and wrong here: "AUTO-APPROVE REFUNDS UNDER $50" shouts.
    render(
      <SwitchRow
        id="auto"
        label="Auto-approve refunds under $50"
        checked={false}
        onCheckedChange={() => {}}
      />,
    );
    expect(screen.getByText('Auto-approve refunds under $50').className).not.toContain('uppercase');
  });

  it('ties the label and the description to the control', () => {
    render(
      <SwitchRow
        id="auto"
        label="Auto-approve refunds under $50"
        description="Anything above always waits for a person."
        checked={false}
        onCheckedChange={() => {}}
      />,
    );
    const control = screen.getByRole('switch', { name: 'Auto-approve refunds under $50' });
    expect(control).toHaveAccessibleDescription('Anything above always waits for a person.');
  });
});

describe('Label', () => {
  it('keeps the micro-label as the default — it is the signature of the system', () => {
    render(<Label htmlFor="x">Name</Label>);
    expect(screen.getByText('Name').className).toContain('uppercase');
  });

  it('renders as a span for a group label, which points at no single control', () => {
    render(<Label as="span">Effort</Label>);
    expect(screen.getByText('Effort').tagName).toBe('SPAN');
  });
});
