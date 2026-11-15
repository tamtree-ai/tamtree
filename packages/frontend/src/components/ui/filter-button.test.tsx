import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { FilterBar } from './filter-button';
import { FilterChip } from './filter-chip';

describe('FilterBar', () => {
  const open = (name: RegExp) =>
    fireEvent.pointerDown(screen.getByRole('button', { name }), {
      button: 0,
      pointerType: 'mouse',
    });

  function more(active: boolean, onRemove = vi.fn()) {
    return [
      {
        id: 'checks',
        label: 'Checks',
        active,
        onRemove,
        chip: <FilterChip label="Any checks" options={[{ value: 'x', label: 'X' }]} />,
      },
    ];
  }

  it('shows pinned chips, and offers the rest behind + Filter', () => {
    render(
      <FilterBar more={more(false)}>
        <FilterChip label="Status" options={[{ value: 'a', label: 'A' }]} />
      </FilterBar>,
    );
    expect(screen.getByRole('group', { name: 'Filters' })).toBeTruthy();
    expect(screen.getByRole('button', { name: /^Status/ })).toBeTruthy();
    expect(screen.queryByRole('button', { name: /^Any checks/ })).toBeNull();

    open(/^\+ Filter/);
    fireEvent.click(screen.getByRole('menuitem', { name: 'Checks' }));
    expect(screen.getByRole('button', { name: /^Any checks/ })).toBeTruthy();
    // Nothing left to offer, so the menu chip goes.
    expect(screen.queryByRole('button', { name: /^\+ Filter/ })).toBeNull();
  });

  /* An active filter is never out of sight — that is what lets the bar carry
     no count. */
  it('always shows an active extra, and its ✕ resets it', () => {
    const onRemove = vi.fn();
    render(
      <FilterBar more={more(true, onRemove)}>
        <FilterChip label="Status" options={[{ value: 'a', label: 'A' }]} />
      </FilterBar>,
    );
    expect(screen.getByRole('button', { name: /^Any checks/ })).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Remove Checks filter' }));
    expect(onRemove).toHaveBeenCalledOnce();
  });

  it('Clear filters calls onClear and sends added extras back to the menu', () => {
    const onClear = vi.fn();
    render(
      <FilterBar onClear={onClear} more={more(false)}>
        <FilterChip label="Status" options={[{ value: 'a', label: 'A' }]} />
      </FilterBar>,
    );
    open(/^\+ Filter/);
    fireEvent.click(screen.getByRole('menuitem', { name: 'Checks' }));
    fireEvent.click(screen.getByRole('button', { name: 'Clear filters' }));
    expect(onClear).toHaveBeenCalledOnce();
    expect(screen.queryByRole('button', { name: /^Any checks/ })).toBeNull();
    expect(screen.getByRole('button', { name: /^\+ Filter/ })).toBeTruthy();
  });
});
