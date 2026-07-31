import { fireEvent, render, screen } from '@testing-library/react';
import { Wrench } from 'lucide-react';
import { describe, expect, it, vi } from 'vitest';

import { AttachmentSection } from './AttachmentSection';
import { toolItem, unavailableItem } from './attachment-items';

const ITEMS = [
  toolItem({
    id: 't1',
    name: 'Look up orders',
    description: 'Find an order by number.',
    side_effecting: false,
    review_status: 'approved',
    mcp_server_id: null,
    mcp_server_name: null,
    kind: 'native',
  }),
  toolItem({
    id: 't2',
    name: 'Issue refunds',
    description: 'Refund a charge.',
    side_effecting: true,
    review_status: 'approved',
    mcp_server_id: 'm1',
    mcp_server_name: 'Stripe',
    kind: 'mcp_external',
  }),
];

function renderSection(props: Partial<React.ComponentProps<typeof AttachmentSection>> = {}) {
  const onAdd = vi.fn();
  const onRemove = vi.fn();
  render(
    <AttachmentSection
      title="Tools"
      hint="what it's allowed to do"
      items={ITEMS}
      empty="This agent has no tools yet — it can only read and write text."
      addLabel="Add tool"
      onAdd={onAdd}
      onRemove={onRemove}
      {...props}
    />,
  );
  return { onAdd, onRemove };
}

describe('AttachmentSection', () => {
  it('renders only what is attached, with its source and risk (AD2)', () => {
    renderSection();
    expect(screen.getByText('Look up orders')).toBeTruthy();
    expect(screen.getByText('Read-only')).toBeTruthy();
    expect(screen.getByText('✋ Approval required')).toBeTruthy();
    expect(screen.getByText(/via Stripe/)).toBeTruthy();
    expect(screen.getByText('2 attached')).toBeTruthy();
  });

  it('explains an empty section instead of just saying none', () => {
    renderSection({ items: [] });
    expect(
      screen.getByText('This agent has no tools yet — it can only read and write text.'),
    ).toBeTruthy();
    expect(screen.getByText('Nothing attached')).toBeTruthy();
    // The add affordance is the same one the populated state shows.
    expect(screen.getByRole('button', { name: /Add tool/ })).toBeTruthy();
  });

  it('reports removals by id so the caller can update form state', () => {
    const { onRemove } = renderSection();
    fireEvent.click(screen.getByRole('button', { name: 'Remove Issue refunds' }));
    expect(onRemove).toHaveBeenCalledWith('t2');
  });

  it('opens the picker from + Add', () => {
    const { onAdd } = renderSection();
    fireEvent.click(screen.getByRole('button', { name: /Add tool/ }));
    expect(onAdd).toHaveBeenCalledTimes(1);
  });

  it('shows an unavailable reference as a removable row', () => {
    const { onRemove } = renderSection({ items: [unavailableItem('ghost-id')] });
    expect(screen.getByText('This item no longer exists — remove it.')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Remove Unavailable' }));
    expect(onRemove).toHaveBeenCalledWith('ghost-id');
  });

  it('renders a per-item icon and a footnote when given them', () => {
    renderSection({ icon: () => '🔎', footnote: <span>Answers cite their sources.</span> });
    expect(screen.getAllByText('🔎')).toHaveLength(2);
    expect(screen.getByText('Answers cite their sources.')).toBeTruthy();
  });

  it('passes a heading icon through to the Section title, aria-hidden (task 7.7)', () => {
    renderSection({ headingIcon: Wrench });
    const heading = screen.getByRole('heading', { name: /^Tools/ });
    expect(heading.querySelector('svg')).toHaveAttribute('aria-hidden', 'true');
  });

  describe('density="page" (task 5.6)', () => {
    it('lists rows in a RowList with a RowAddButton footer, not the compact header button', () => {
      renderSection({ density: 'page' });
      expect(screen.getByText('Look up orders')).toBeTruthy();
      // The compact header's own "N attached" caption is gone in page mode --
      // the count moves onto the Section heading instead.
      expect(screen.queryByText('2 attached')).toBeNull();
      expect(screen.getByText('· 2 selected')).toBeTruthy();
      expect(screen.getByRole('button', { name: 'Add tool' })).toBeTruthy();
    });

    it('states the catalog size only when given one (never guessed)', () => {
      renderSection({ density: 'page', available: 112 });
      expect(screen.getByRole('button', { name: /112 available/ })).toBeTruthy();
    });

    it('omits the count entirely when the catalog size is unknown', () => {
      renderSection({ density: 'page' });
      const button = screen.getByRole('button', { name: /Add tool/ });
      expect(button.textContent).not.toMatch(/available/);
    });

    it('still explains an empty section and offers the add row', () => {
      renderSection({ density: 'page', items: [] });
      expect(
        screen.getByText('This agent has no tools yet — it can only read and write text.'),
      ).toBeTruthy();
      expect(screen.getByRole('button', { name: 'Add tool' })).toBeTruthy();
    });
  });
});
