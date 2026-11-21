import { render, screen } from '@testing-library/react';
import { Activity, Settings } from 'lucide-react';
import { describe, expect, it } from 'vitest';

import { Disclosure } from './disclosure';
import { RailEmpty, RailStat, RailWidget } from './rail-widget';

describe('Disclosure', () => {
  it('is closed by default and opens when asked', () => {
    const { container, rerender } = render(
      <Disclosure title="Advanced settings">
        <p>knobs</p>
      </Disclosure>,
    );
    expect(container.querySelector('details')).not.toHaveAttribute('open');

    rerender(
      <Disclosure title="Advanced settings" defaultOpen>
        <p>knobs</p>
      </Disclosure>,
    );
    expect(container.querySelector('details')).toHaveAttribute('open');
  });

  it('uses native details/summary so keyboard and AT support come free', () => {
    const { container } = render(
      <Disclosure title="Advanced settings" description="You usually don't need these.">
        <p>knobs</p>
      </Disclosure>,
    );
    // A `useState` reimplementation would have to re-earn all of this.
    expect(container.querySelector('details > summary')).not.toBeNull();
    expect(screen.getByText('Advanced settings')).toBeInTheDocument();
    expect(screen.getByText("You usually don't need these.")).toBeInTheDocument();
  });

  it('renders its content and an optional icon', () => {
    render(
      <Disclosure icon={Settings} title="Advanced" defaultOpen>
        <p>knobs</p>
      </Disclosure>,
    );
    expect(screen.getByText('knobs')).toBeInTheDocument();
  });
});

describe('RailWidget', () => {
  it('renders an uppercase label, a right slot and a body', () => {
    render(
      <RailWidget label="Activity" right="last 7 days">
        <p>body</p>
      </RailWidget>,
    );
    const heading = screen.getByRole('heading', { name: 'Activity', level: 3 });
    expect(heading.className).toContain('uppercase');
    expect(screen.getByText('last 7 days')).toBeInTheDocument();
    expect(screen.getByText('body')).toBeInTheDocument();
  });

  it('labels in the micro-label grey, not brand (enterprise-ui-polish T11)', () => {
    render(
      <RailWidget label="Activity">
        <p>body</p>
      </RailWidget>,
    );
    const heading = screen.getByRole('heading', { name: 'Activity' });
    expect(heading.className).toContain('text-ink-3');
    expect(heading.className).not.toContain('brand');
  });

  it('renders an optional leading icon, aria-hidden, without changing the accessible name (task 7.6)', () => {
    const { container } = render(
      <RailWidget icon={Activity} label="Activity">
        <p>body</p>
      </RailWidget>,
    );
    expect(screen.getByRole('heading', { name: 'Activity' })).toBeInTheDocument();
    const icon = container.querySelector('svg');
    expect(icon).not.toBeNull();
    expect(icon).toHaveAttribute('aria-hidden');
  });
});

describe('RailStat', () => {
  it('renders figures as tabular-nums so a column does not jitter', () => {
    render(<RailStat label="Runs" value="1,247" />);
    expect(screen.getByText('1,247').className).toContain('tabular-nums');
  });
});

describe('RailEmpty', () => {
  it('carries a sentence rather than a zero (IA10)', () => {
    render(<RailEmpty>No runs in the last 7 days.</RailEmpty>);
    const text = screen.getByText('No runs in the last 7 days.');
    expect(text).toBeInTheDocument();
    expect(text.textContent).not.toMatch(/^0$/);
  });
});
