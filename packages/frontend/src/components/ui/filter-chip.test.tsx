import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { FilterChip, FilterChipGroup, SortChip } from './filter-chip';

describe('FilterChipGroup', () => {
  const items = [
    { value: 'all', label: 'Any risk' },
    { value: 'readonly', label: 'Read-only' },
    { value: 'approval', label: 'Needs approval' },
  ] as const;

  it('marks the selected chip active and reports selection on click', () => {
    const onChange = vi.fn();
    render(
      <FilterChipGroup aria-label="Risk" items={[...items]} value="all" onChange={onChange} />,
    );
    expect(screen.getByRole('button', { name: 'Any risk' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    expect(screen.getByRole('button', { name: 'Read-only' })).toHaveAttribute(
      'aria-pressed',
      'false',
    );
    fireEvent.click(screen.getByRole('button', { name: 'Needs approval' }));
    expect(onChange).toHaveBeenCalledWith('approval');
  });

  it('shows a facet count after the label', () => {
    render(
      <FilterChipGroup
        aria-label="Kind"
        items={[
          { value: '', label: 'All', count: 97 },
          { value: 'video', label: 'Video', count: 27 },
        ]}
        value=""
        onChange={() => {}}
      />,
    );
    expect(screen.getByRole('button', { name: 'Video 27' })).toHaveAttribute('aria-pressed', 'false');
    expect(screen.getByRole('button', { name: 'All 97' })).toHaveAttribute('aria-pressed', 'true');
  });
});

describe('FilterChip', () => {
  it('opens a menu and reports the chosen option when given options', async () => {
    const onSelect = vi.fn();
    render(
      <FilterChip
        label="Model"
        options={[
          { value: 'gpt-4', label: 'gpt-4' },
          { value: 'claude', label: 'claude' },
        ]}
        onSelect={onSelect}
      />,
    );
    const trigger = screen.getByRole('button', { name: /Model/ });
    fireEvent.pointerDown(trigger, { button: 0, pointerType: 'mouse' });
    fireEvent.click(await screen.findByText('claude'));
    expect(onSelect).toHaveBeenCalledWith('claude');
  });
});

describe('FilterChip, on a control with no neutral position', () => {
  const SORTS = [
    { value: 'updated', label: 'Recently updated' },
    { value: 'name', label: 'Name' },
  ];

  it('rests neutral while the selection is the default', () => {
    // Sort always has a value, so `selected !== undefined` lit the chip
    // permanently — the loudest thing in the toolbar was the one control the
    // user had not touched.
    const { container } = render(
      <FilterChip label="Sort" options={SORTS} selected="updated" defaultValue="updated" />,
    );
    expect(container.querySelector('button')?.className).not.toContain('bg-brand-soft');
  });

  it('lights up once the selection moves off the default', () => {
    const { container } = render(
      <FilterChip label="Sort" options={SORTS} selected="name" defaultValue="updated" />,
    );
    expect(container.querySelector('button')?.className).toContain('bg-brand-soft');
  });

  it('still lights up on any selection when there is no stated default', () => {
    const { container } = render(<FilterChip label="Model" options={SORTS} selected="name" />);
    expect(container.querySelector('button')?.className).toContain('bg-brand-soft');
  });
});

describe('SortChip', () => {
  const OPTIONS = [
    { value: 'updated', label: 'Updated', natural: 'desc' as const },
    { value: 'name', label: 'Name', natural: 'asc' as const },
  ];

  it('names the key and flips the direction from the arrow button', () => {
    const onChange = vi.fn();
    render(
      <SortChip options={OPTIONS} sort={{ key: 'updated', direction: 'desc' }} isDefault onChange={onChange} />,
    );
    expect(screen.getByRole('button', { name: /Sort: Updated/ })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /switch to ascending/ }));
    expect(onChange).toHaveBeenCalledWith({ key: 'updated', direction: 'asc' });
  });

  it('picks a new key in that key\'s natural direction', async () => {
    const onChange = vi.fn();
    render(
      <SortChip options={OPTIONS} sort={{ key: 'updated', direction: 'desc' }} isDefault onChange={onChange} />,
    );
    fireEvent.pointerDown(screen.getByRole('button', { name: /Sort: Updated/ }), { button: 0, pointerType: 'mouse' });
    fireEvent.click(await screen.findByText('Name'));
    expect(onChange).toHaveBeenCalledWith({ key: 'name', direction: 'asc' });
  });

  it('rests unlit at the default and lights up off it', () => {
    const { rerender } = render(
      <SortChip options={OPTIONS} sort={{ key: 'updated', direction: 'desc' }} isDefault onChange={vi.fn()} />,
    );
    expect(screen.getByRole('button', { name: /Sort: Updated/ }).className).not.toContain('bg-brand-soft');
    rerender(
      <SortChip options={OPTIONS} sort={{ key: 'name', direction: 'asc' }} isDefault={false} onChange={vi.fn()} />,
    );
    expect(screen.getByRole('button', { name: /Sort: Name/ }).className).toContain('bg-brand-soft');
  });
});
