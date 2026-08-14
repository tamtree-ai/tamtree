import { render, screen } from '@testing-library/react';
import { KeyRound } from 'lucide-react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it } from 'vitest';

import { NavCard } from './nav-card';

function mount(node: React.ReactNode) {
  return render(<MemoryRouter>{node}</MemoryRouter>);
}

describe('NavCard', () => {
  /* The whole card is a click target, but there must be exactly one link and it
     must be named by the title — a second link, or a card-shaped anonymous one,
     is the defect this construction exists to avoid. */
  it('exposes one link, named by the title', () => {
    mount(<NavCard to="/settings/keys" icon={KeyRound} title="API keys" description="Mint and revoke keys." />);

    const links = screen.getAllByRole('link');
    expect(links).toHaveLength(1);
    expect(links[0]).toHaveAccessibleName('API keys');
    expect(links[0]).toHaveAttribute('href', '/settings/keys');
  });

  it('renders the description, and omits the element entirely without one', () => {
    const { rerender } = mount(
      <NavCard to="/a" icon={KeyRound} title="With" description="The line under it." />,
    );
    expect(screen.getByText('The line under it.')).toBeInTheDocument();

    rerender(
      <MemoryRouter>
        <NavCard to="/a" icon={KeyRound} title="Without" />
      </MemoryRouter>,
    );
    expect(screen.queryByText('The line under it.')).toBeNull();
  });

  it('renders a badge on the title line', () => {
    mount(<NavCard to="/a" icon={KeyRound} title="Vouchers" badge={<span>Beta</span>} />);
    expect(screen.getByText('Beta')).toBeInTheDocument();
  });

  /* The icon and the chevron are ornament for a sighted reader: the link's name
     already says where the card goes, and a screen reader announcing "key icon,
     API keys, chevron right" is three names for one destination. */
  it('hides both glyphs from assistive tech', () => {
    const { container } = mount(<NavCard to="/a" icon={KeyRound} title="API keys" />);
    const glyphs = container.querySelectorAll('svg, [aria-hidden="true"]');
    expect(glyphs.length).toBeGreaterThan(0);
    for (const svg of container.querySelectorAll('svg')) {
      // Either the svg itself or the wash wrapping it carries the flag.
      expect(svg.closest('[aria-hidden="true"]')).not.toBeNull();
    }
  });
});
