import { render, screen } from '@testing-library/react';
import { Workflow } from 'lucide-react';
import { describe, expect, it } from 'vitest';

import { hue } from '../../lib/identity';
import { IdentityTile } from './identity-tile';

describe('IdentityTile', () => {
  it('renders the monogram derived from the label', () => {
    render(<IdentityTile id="server-1" label="GitHub connector" />);
    expect(screen.getByText('GC')).toBeInTheDocument();
  });

  it('derives its hue from the id, not the label', () => {
    const id = '019fb68e-03ad-72a1-be45-c85466d5c87a';
    const bucket = hue(id);
    const { container } = render(<IdentityTile id={id} label="Anything" />);
    expect(container.firstElementChild?.className).toContain(`bg-identity-${bucket}-soft`);
  });

  it('lets a warning tone override the derived hue', () => {
    const { container } = render(<IdentityTile id="server-1" label="X" tone="warn" />);
    expect(container.firstElementChild?.className).toContain('bg-warn-soft');
  });

  it('defaults to the 40px card size', () => {
    const { container } = render(<IdentityTile id="server-1" label="X" />);
    expect(container.firstElementChild?.className).toContain('h-10');
  });

  it('renders the 28px table-cell size on request', () => {
    const { container } = render(<IdentityTile id="server-1" label="X" size="sm" />);
    expect(container.firstElementChild?.className).toContain('h-7');
  });

  it('goes neutral on request: grey ground, one letter, no derived hue (D3)', () => {
    const { container } = render(<IdentityTile id="server-1" label="GitHub connector" neutral />);
    const tile = container.firstElementChild as HTMLElement;
    expect(tile.textContent).toBe('G');
    expect(tile.className).toContain('bg-surface-2');
    expect(tile.className).not.toMatch(/bg-identity-/);
  });

  it('draws an icon in place of letters, on the neutral ground', () => {
    const { container } = render(<IdentityTile id="flow-1" label="Support triage" icon={Workflow} />);
    const tile = container.firstElementChild as HTMLElement;
    expect(tile.querySelector('svg')).not.toBeNull();
    expect(tile.textContent).toBe('');
    expect(tile.className).toContain('bg-surface-2');
  });

  it('still lets a warning outrank the neutral ground', () => {
    const { container } = render(<IdentityTile id="flow-1" label="X" icon={Workflow} tone="warn" />);
    expect(container.firstElementChild?.className).toContain('bg-warn-soft');
  });
});
