import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

import { EntityCard, EntityCardSkeleton } from './entity-card';

function renderCard(props: Partial<Parameters<typeof EntityCard>[0]> = {}) {
  return render(
    <MemoryRouter initialEntries={['/list']}>
      <Routes>
        <Route
          path="/list"
          element={
            <EntityCard to="/list/item-1" title="Employee handbook" {...props} />
          }
        />
        <Route path="/list/item-1" element={<div>Detail page</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('EntityCard', () => {
  it('makes the title a real Link, not a div onClick', () => {
    renderCard();
    const link = screen.getByRole('link', { name: 'Employee handbook' });
    expect(link).toHaveAttribute('href', '/list/item-1');
  });

  it('navigates on a click anywhere the overlay covers, via the title Link', () => {
    renderCard();
    fireEvent.click(screen.getByRole('link', { name: 'Employee handbook' }));
    expect(screen.getByText('Detail page')).toBeInTheDocument();
  });

  it('does not navigate when an action button inside the card is clicked', () => {
    const onRemove = vi.fn((event: React.MouseEvent) => event.preventDefault());
    renderCard({
      actions: (
        <button type="button" onClick={onRemove}>
          Remove
        </button>
      ),
    });
    fireEvent.click(screen.getByRole('button', { name: 'Remove' }));
    expect(onRemove).toHaveBeenCalledTimes(1);
    expect(screen.queryByText('Detail page')).not.toBeInTheDocument();
  });

  it('reveals actions via focus-within, not display:none', () => {
    renderCard({
      actions: (
        <button type="button" onClick={() => {}}>
          Remove
        </button>
      ),
    });
    const actionsWrapper = screen.getByRole('button', { name: 'Remove' }).parentElement;
    expect(actionsWrapper?.className).not.toContain('hidden');
    expect(actionsWrapper?.className).toContain('group-focus-within:opacity-100');
  });

  it('renders `pin` alongside `actions`, independent of the hover-reveal wrapper (task 7.4)', () => {
    renderCard({
      pin: <button type="button">Pin</button>,
      actions: (
        <button type="button" onClick={() => {}}>
          Remove
        </button>
      ),
    });
    const pinButton = screen.getByRole('button', { name: 'Pin' });
    // Unlike `actions`, `pin` sits outside the opacity-0/group-hover wrapper —
    // the caller (not EntityCard) controls whether it stays visible.
    expect(pinButton.parentElement?.className ?? '').not.toContain('opacity-0');
  });

  it('clamps description to two lines and omits it when absent', () => {
    const { rerender } = renderCard({ description: 'A long description' });
    expect(screen.getByText('A long description').className).toContain('line-clamp-2');
    rerender(
      <MemoryRouter initialEntries={['/list']}>
        <EntityCard to="/list/item-1" title="No description" />
      </MemoryRouter>,
    );
    expect(screen.queryByText('A long description')).not.toBeInTheDocument();
  });

  it('defaults to a neutral border', () => {
    const { container } = renderCard();
    expect(container.querySelector('.group')?.className).toContain('border-line');
  });

  /* Meridian rule 05: status is a 3px left edge, not a tinted border. Tinting
     the whole border made the *card* look like the problem, and at three-across
     it turned a grid into a colour field. Still never the only signal — the
     caller surfaces the reason in a chip, badge or the identity tile. */
  it('carries status on the left edge, not the border', () => {
    const { container: warn } = renderCard({ tone: 'warn' });
    expect(warn.querySelector('.group')?.className).toContain('before:border-l-warn');
    const { container: danger } = renderCard({ tone: 'danger' });
    expect(danger.querySelector('.group')?.className).toContain('before:border-l-danger');
    // The border stays neutral, doing its one job of saying where the card ends.
    expect(danger.querySelector('.group')?.className).toContain('border-line');
  });

  it('renders `metrics` between `chips` and `footer`', () => {
    renderCard({
      chips: <span>Chips row</span>,
      metrics: <span>Sparkline</span>,
      footer: <span>Footer row</span>,
    });
    const card = screen.getByText('Chips row').closest('.group');
    const html = card?.innerHTML ?? '';
    expect(html.indexOf('Chips row')).toBeLessThan(html.indexOf('Sparkline'));
    expect(html.indexOf('Sparkline')).toBeLessThan(html.indexOf('Footer row'));
  });

  it('renders no cover band when the caller passes none (the common case)', () => {
    renderCard();
    expect(screen.queryByTestId('entity-card-cover')).not.toBeInTheDocument();
  });

  it('renders the cover slot above everything else when passed', () => {
    renderCard({
      cover: <div data-testid="entity-card-cover">Cover</div>,
      chips: <span>Chips row</span>,
    });
    const card = screen.getByText('Chips row').closest('.group');
    const html = card?.innerHTML ?? '';
    expect(screen.getByTestId('entity-card-cover')).toBeInTheDocument();
    expect(html.indexOf('Cover')).toBeLessThan(html.indexOf('Chips row'));
  });
});

describe('EntityCard, on names that do not fit', () => {
  const LONG = 'Quarterly cross-border VAT reconciliation and refund eligibility assessor';

  it('gives the title two lines, because the name is the card identity', () => {
    // Single-line `truncate` rendered a 90-character name as about 28
    // characters, with no tooltip and no second line — and the title is the
    // card's own link text. Names here are user-chosen and frequently long.
    render(
      <MemoryRouter>
        <EntityCard to="/x" title={LONG} />
      </MemoryRouter>,
    );
    const link = screen.getByRole('link', { name: LONG });
    expect(link.className).toContain('line-clamp-2');
    expect(link.className).not.toContain('truncate');
  });

  it('hands the rest to a hover when two lines still are not enough', () => {
    render(
      <MemoryRouter>
        <EntityCard to="/x" title={LONG} />
      </MemoryRouter>,
    );
    expect(screen.getByRole('link', { name: LONG })).toHaveAttribute('title', LONG);
  });

  it('sets no title attribute when the title is not plain text to put in one', () => {
    render(
      <MemoryRouter>
        <EntityCard to="/x" title={<span>Composed</span>} />
      </MemoryRouter>,
    );
    expect(screen.getByRole('link')).not.toHaveAttribute('title');
  });

  it('wraps the footer rather than squeezing whichever child can shrink', () => {
    const { container } = render(
      <MemoryRouter>
        <EntityCard to="/x" title="X" footer={<span>Footer row</span>} />
      </MemoryRouter>,
    );
    const footer = screen.getByText('Footer row').parentElement;
    expect(footer?.className).toContain('flex-wrap');
    expect(container).toBeTruthy();
  });
});

/* The skeleton lives in the same file as the card because the only thing that
   keeps the two shapes in step is editing them together — five listing pages
   had each drifted their own copy. Its job is that the loading→loaded swap
   does not reflow, so what matters is the box, not the contents. */
describe('EntityCardSkeleton', () => {
  it('reserves the card box so the swap does not reflow', () => {
    const { container } = render(<EntityCardSkeleton />);
    const box = container.firstElementChild as HTMLElement;
    expect(box.className).toContain('min-h-[128px]');
    expect(box.className).toContain('rounded');
    expect(box.className).toContain('border-line');
  });
});
