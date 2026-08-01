import { render, screen } from '@testing-library/react';
import { fireEvent } from '@testing-library/react';
import { Wrench } from 'lucide-react';
import { describe, expect, it, vi } from 'vitest';

import { Badge } from './badge';
import { IconChip } from './icon-chip';
import { Identifier } from './identifier';
import { Row, RowAddButton, RowList } from './row-list';

describe('Row', () => {
  it('renders icon, title, meta, badge and actions', () => {
    render(
      <Row
        icon={<IconChip icon={Wrench} tone="neutral" size={32} />}
        title="dummy_calculate"
        meta={<Identifier>shopify.lookup_order</Identifier>}
        badge={<Badge tone="warning">Approval required</Badge>}
        actions={<button type="button">Remove</button>}
      />,
    );
    expect(screen.getByText('dummy_calculate')).toBeInTheDocument();
    expect(screen.getByText('shopify.lookup_order')).toBeInTheDocument();
    expect(screen.getByText('Approval required')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Remove' })).toBeInTheDocument();
  });

  it('truncates over a zero-minimum track — the ~7700px layout defect', () => {
    // jsdom lays out no widths, so the guard has to be the declaration: the
    // body must be `min-w-0` and the lines `truncate`, or a long description
    // sizes the grid track instead of ellipsing.
    const { container } = render(<Row title="t" meta="a very long description" />);
    const body = container.querySelector('.min-w-0');
    expect(body).not.toBeNull();
    expect(body?.querySelector('.truncate')).not.toBeNull();
  });

  it('omits the meta line entirely when there is none', () => {
    const { container } = render(<Row title="t" />);
    expect(container.querySelectorAll('.truncate')).toHaveLength(1);
  });
});

describe('RowAddButton', () => {
  it('states the catalog size when it knows it', () => {
    render(<RowAddButton label="Add a tool" available={112} onClick={() => {}} />);
    expect(screen.getByRole('button', { name: /112 available/ })).toBeInTheDocument();
  });

  it('never guesses a count it was not given', () => {
    render(<RowAddButton label="Add a tool" onClick={() => {}} />);
    const button = screen.getByRole('button', { name: /Add a tool/ });
    expect(button).toBeInTheDocument();
    expect(button.textContent).not.toMatch(/available/);
    expect(button.textContent).not.toMatch(/\d/);
  });

  it('fires onClick and honours disabled', () => {
    const onClick = vi.fn();
    const { rerender } = render(<RowAddButton label="Add" onClick={onClick} />);
    fireEvent.click(screen.getByRole('button'));
    expect(onClick).toHaveBeenCalledTimes(1);

    rerender(<RowAddButton label="Add" onClick={onClick} disabled />);
    expect(screen.getByRole('button')).toBeDisabled();
  });
});

describe('RowList', () => {
  it('stacks rows and an add footer', () => {
    render(
      <RowList>
        <Row title="one" />
        <Row title="two" />
        <RowAddButton label="Add" onClick={() => {}} />
      </RowList>,
    );
    expect(screen.getByText('one')).toBeInTheDocument();
    expect(screen.getByText('two')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Add/ })).toBeInTheDocument();
  });
});

describe('IconChip tones', () => {
  it('maps every semantic tone onto its soft/ink token pair', () => {
    const cases = [
      ['good', 'bg-good-soft'],
      ['warning', 'bg-warning-soft'],
      ['critical', 'bg-critical-soft'],
      ['neutral', 'bg-neutral-soft'],
      ['running', 'bg-running-soft'],
      ['brand', 'bg-brand-soft'],
    ] as const;
    for (const [tone, expected] of cases) {
      const { container, unmount } = render(<IconChip icon={Wrench} tone={tone} />);
      expect(container.firstElementChild?.className).toContain(expected);
      unmount();
    }
  });

  it('stays decorative for assistive tech', () => {
    const { container } = render(<IconChip icon={Wrench} />);
    expect(container.firstElementChild).toHaveAttribute('aria-hidden');
  });
});

describe('Identifier', () => {
  it('renders machine text in the mono token, not a webfont', () => {
    render(<Identifier>shopify.lookup_order</Identifier>);
    expect(screen.getByText('shopify.lookup_order').className).toContain('font-mono');
  });
});
