import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { SegmentedTabs } from './segmented-tabs';

const OPTIONS = [
  { value: 'map', label: 'Map' },
  { value: 'timing', label: 'Timing' },
] as const;

describe('SegmentedTabs', () => {
  it('names the group and marks the showing option pressed', () => {
    render(
      <SegmentedTabs aria-label="View" value="map" onChange={() => {}} options={[...OPTIONS]} />,
    );
    const group = screen.getByRole('group', { name: 'View' });
    expect(within(group).getByRole('button', { name: 'Map' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    expect(within(group).getByRole('button', { name: 'Timing' })).toHaveAttribute(
      'aria-pressed',
      'false',
    );
  });

  it('reports the value picked, not the one showing', () => {
    const onChange = vi.fn();
    render(
      <SegmentedTabs aria-label="View" value="map" onChange={onChange} options={[...OPTIONS]} />,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Timing' }));
    expect(onChange).toHaveBeenCalledWith('timing');
  });

  /* The tray is the control. A row of bare buttons with one boxed reads as a
     button that is on beside some text, and nothing says the two are
     alternatives — which is what the design's `.tabs` background exists to
     say before a word of it is read. */
  it('draws the chosen option as a card lifted out of a tinted tray', () => {
    render(
      <SegmentedTabs aria-label="View" value="timing" onChange={() => {}} options={[...OPTIONS]} />,
    );
    expect(screen.getByRole('group', { name: 'View' }).className).toContain('bg-surface-2');
    expect(screen.getByRole('button', { name: 'Timing' }).className).toContain('bg-surface');
    expect(screen.getByRole('button', { name: 'Map' }).className).not.toContain('bg-surface');
  });
});
