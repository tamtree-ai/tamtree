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
    allow_autonomous: false,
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
    allow_autonomous: false,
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

/** Every grouped section starts collapsed (issue 8 follow-up) — expand every
 *  group header so a test can see the rows underneath. */
function expandAllGroups() {
  screen
    .getAllByRole('button')
    .filter((button) => button.hasAttribute('aria-expanded'))
    .forEach((button) => fireEvent.click(button));
}

describe('AttachmentSection', () => {
  it('renders only what is attached, with its source and risk (AD2)', () => {
    renderSection();
    expandAllGroups();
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
    expandAllGroups();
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
    expandAllGroups();
    expect(screen.getAllByText('🔎')).toHaveLength(2);
    expect(screen.getByText('Answers cite their sources.')).toBeTruthy();
  });

  it('passes a heading icon through to the Section title, aria-hidden (task 7.7)', () => {
    renderSection({ headingIcon: Wrench });
    const heading = screen.getByRole('heading', { name: /^Tools/ });
    expect(heading.querySelector('svg')).toHaveAttribute('aria-hidden', 'true');
  });

  describe('grouping by MCP server (issue 8 follow-up)', () => {
    const GROUPED_ITEMS = [
      toolItem({
        id: 't1',
        name: 'Archive ticket',
        description: '',
        side_effecting: true,
        review_status: 'approved',
        mcp_server_id: 'm1',
        mcp_server_name: 'Asana MCP',
        kind: 'mcp_external',
        allow_autonomous: false,
      }),
      toolItem({
        id: 't2',
        name: 'Get label',
        description: '',
        side_effecting: false,
        review_status: 'approved',
        mcp_server_id: 'm1',
        mcp_server_name: 'Asana MCP',
        kind: 'mcp_external',
        allow_autonomous: false,
      }),
      toolItem({
        id: 't3',
        name: 'Archive attachment',
        description: '',
        side_effecting: true,
        review_status: 'approved',
        mcp_server_id: 'm2',
        mcp_server_name: 'Auth0 MCP',
        kind: 'mcp_external',
        allow_autonomous: false,
      }),
      toolItem({
        id: 't4',
        name: 'Local echo',
        description: '',
        side_effecting: false,
        review_status: 'approved',
        mcp_server_id: null,
        mcp_server_name: null,
        kind: 'native',
        allow_autonomous: false,
      }),
    ];

    it('clusters attached tools under a header row per MCP server, alphabetically with Built-in last', () => {
      renderSection({ items: GROUPED_ITEMS, density: 'page' });
      const headings = screen.getAllByText(/ tools? attached$/).map((el) => el.textContent);
      expect(headings).toEqual(['2 tools attached', '1 tool attached', '1 tool attached']);
      const names = ['Asana MCP', 'Auth0 MCP', 'Built-in'].map(
        (label) => screen.getByRole('button', { name: new RegExp(`^${label}`) }).textContent,
      );
      expect(names).toEqual([
        'Asana MCP2 tools attached',
        'Auth0 MCP1 tool attached',
        'Built-in1 tool attached',
      ]);
    });

    it('does not add a group header row when nothing carries a groupId', () => {
      // Skills/knowledge/policies never set groupId — flat rendering, no headers.
      renderSection({
        items: [
          { id: 'p1', name: 'Refund policy', detail: 'v1' },
          { id: 'p2', name: 'Escalation policy', detail: 'v2' },
        ],
      });
      expect(screen.queryByText(/ tools? attached$/)).toBeNull();
    });

    it('still lets each grouped row be removed by id', () => {
      const { onRemove } = renderSection({ items: GROUPED_ITEMS, density: 'page' });
      expandAllGroups();
      fireEvent.click(screen.getByRole('button', { name: 'Remove Get label' }));
      expect(onRemove).toHaveBeenCalledWith('t2');
    });

    it('starts every group collapsed — a dozen-plus tools across servers is the unscannable list this fixes', () => {
      renderSection({ items: GROUPED_ITEMS, density: 'page' });
      const asanaHeader = screen.getByRole('button', { name: /^Asana MCP/ });
      expect(asanaHeader).toHaveAttribute('aria-expanded', 'false');
      expect(screen.queryByText('Archive ticket')).toBeNull();
      expect(screen.queryByText('Archive attachment')).toBeNull();
    });

    it('expands and re-collapses a group, showing and hiding only its own rows', () => {
      renderSection({ items: GROUPED_ITEMS, density: 'page' });
      const asanaHeader = screen.getByRole('button', { name: /^Asana MCP/ });

      fireEvent.click(asanaHeader);
      expect(asanaHeader).toHaveAttribute('aria-expanded', 'true');
      expect(screen.getByText('Archive ticket')).toBeTruthy();
      expect(screen.getByText('Get label')).toBeTruthy();
      // Expanding one group doesn't reveal a sibling group's still-collapsed rows.
      expect(screen.queryByText('Archive attachment')).toBeNull();

      fireEvent.click(asanaHeader);
      expect(asanaHeader).toHaveAttribute('aria-expanded', 'false');
      expect(screen.queryByText('Archive ticket')).toBeNull();
    });

    it('opens the picker pre-expanded to a group via its own "Add" shortcut', () => {
      const onAddToGroup = vi.fn();
      renderSection({ items: GROUPED_ITEMS, density: 'page', onAddToGroup });
      fireEvent.click(screen.getByRole('button', { name: 'Add another Asana MCP tool' }));
      expect(onAddToGroup).toHaveBeenCalledWith('m1');
    });

    it('does not offer a group-level "Add" shortcut when the caller has no group-aware picker', () => {
      renderSection({ items: GROUPED_ITEMS, density: 'page' });
      expect(screen.queryByRole('button', { name: /^Add another/ })).toBeNull();
    });

    it('removes every row in a group at once via "Remove all"', () => {
      const { onRemove } = renderSection({ items: GROUPED_ITEMS, density: 'page' });
      fireEvent.click(screen.getByRole('button', { name: 'Remove all Asana MCP tools' }));
      expect(onRemove).toHaveBeenCalledWith('t1');
      expect(onRemove).toHaveBeenCalledWith('t2');
      expect(onRemove).not.toHaveBeenCalledWith('t3');
    });
  });

  describe('density="page" (task 5.6)', () => {
    it('lists rows in a RowList with a RowAddButton footer, not the compact header button', () => {
      renderSection({ density: 'page' });
      expandAllGroups();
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
