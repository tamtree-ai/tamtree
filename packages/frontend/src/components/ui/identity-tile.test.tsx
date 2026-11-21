import { render, screen } from '@testing-library/react';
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

  it('always draws the hued monogram, the one look every list shares (D10)', () => {
    const { container } = render(<IdentityTile id="server-1" label="GitHub connector" size="sm" />);
    const tile = container.firstElementChild as HTMLElement;
    expect(tile.textContent).toBe('GC');
    expect(tile.className).toMatch(/bg-identity-\d+-soft/);
    expect(tile.className).not.toContain('bg-surface-2');
  });
});
