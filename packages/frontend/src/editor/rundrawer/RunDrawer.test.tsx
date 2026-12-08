import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { RunDrawer, type RunDrawerProps } from './RunDrawer';
import { DRAWER_COLLAPSED_PX } from './drawer-layout';

function mount(overrides: Partial<RunDrawerProps> = {}) {
  const props: RunDrawerProps = {
    mode: 'docked',
    height: 270,
    resizing: false,
    onModeChange: vi.fn(),
    onToggleExpand: vi.fn(),
    onStartResize: vi.fn(),
    onResetLayout: vi.fn(),
    title: 'Run',
    ...overrides,
  };
  const view = render(
    <RunDrawer {...props}>
      <p>tree goes here</p>
    </RunDrawer>,
  );
  return { ...view, props };
}

describe('RunDrawer', () => {
  it('takes the height it was given, as a row rather than an overlay', () => {
    mount({ height: 320 });
    const drawer = screen.getByRole('region', { name: 'Run' });
    expect(drawer).toHaveStyle({ height: '320px' });
    // A row, not a sheet: the canvas above it shrinks instead of hiding.
    expect(drawer.className).not.toContain('absolute');
  });

  it('collapses to its header and stops rendering the body', () => {
    mount({ mode: 'collapsed' });
    expect(screen.getByRole('region', { name: 'Run' })).toHaveStyle({
      height: `${DRAWER_COLLAPSED_PX}px`,
    });
    // Not merely hidden: a collapsed drawer that still mounted its body would
    // keep fetching and re-rendering a surface nobody can see.
    expect(screen.queryByText('tree goes here')).not.toBeInTheDocument();
  });

  it('covers the whole editor when expanded, and offers the way back', () => {
    mount({ mode: 'expanded' });
    const drawer = screen.getByRole('region', { name: 'Run' });
    expect(drawer.className).toContain('absolute');
    expect(drawer.className).toContain('inset-0');
    // Above the inspector's z-30, which is rendered after this in the tree and
    // would otherwise paint over an "expanded" drawer.
    expect(drawer.className).toContain('z-40');
    // No inline height — the overlay is sized by its container, and a leftover
    // 270px here would be a drawer that says "expanded" and shows a strip.
    expect(drawer.style.height).toBe('');
    expect(screen.getByRole('button', { name: 'Restore run drawer' })).toBeInTheDocument();
  });

  it('stops at the step panel\u2019s edge so the panel can run to the floor', () => {
    mount({ rightInset: 'var(--inspector-w)' });
    const drawer = screen.getByRole('region', { name: 'Run' });
    expect(drawer.style.marginRight).toBe('var(--inspector-w)');
    // One transition for both, so the drawer's edge and the panel's arrive
    // together — the corner they share would otherwise flash empty.
    expect(drawer.className).toContain('transition-[height,margin-right]');
  });

  it('takes the whole width back when no step is open', () => {
    mount();
    expect(screen.getByRole('region', { name: 'Run' }).style.marginRight).toBe('0px');
  });

  it('insets nothing while it is the whole window', () => {
    // The caller already answers `0px` here; this is the second half of that
    // promise — expanded carries no inline box at all.
    mount({ mode: 'expanded', rightInset: 'var(--inspector-w)' });
    expect(screen.getByRole('region', { name: 'Run' }).style.marginRight).toBe('');
  });

  it('offers no resize grip where there is nothing to resize', () => {
    mount({ mode: 'collapsed' });
    expect(screen.queryByRole('separator', { name: 'Resize run drawer' })).not.toBeInTheDocument();
    mount({ mode: 'expanded' });
    expect(screen.queryByRole('separator', { name: 'Resize run drawer' })).not.toBeInTheDocument();
  });

  it('toggles between collapsed and docked from the header', () => {
    const { props } = mount();
    fireEvent.click(screen.getByRole('button', { expanded: true }));
    expect(props.onModeChange).toHaveBeenCalledWith('collapsed');
  });

  it('puts the collapse control in the middle of the bar, between equal halves', () => {
    mount({ subtitle: <span>#48 · just now · Succeeded</span> });
    const collapse = screen.getByRole('button', { name: 'Collapse run drawer' });
    // The title is text now, not the control: a chevron beside the word "Run"
    // read as a disclosure triangle for the word rather than for the row.
    expect(screen.getByText('Run').tagName).toBe('SPAN');
    // Centred by geometry — a growing half on each side — so the grabber cannot
    // drift onto the headline as the bar narrows.
    const [left, right] = [collapse.previousElementSibling!, collapse.nextElementSibling!];
    expect(left.className).toContain('flex-1');
    expect(right.className).toContain('flex-1');
    // The headline gives way inside its own half instead of shoving the centre.
    expect(left.className).toContain('min-w-0');
  });

  it('starts a resize from the top edge', () => {
    const { props } = mount();
    fireEvent.pointerDown(screen.getByRole('separator', { name: 'Resize run drawer' }));
    expect(props.onStartResize).toHaveBeenCalled();
  });

  it('resets this dock on a double-click of the grip, and says so where it can', () => {
    const { props } = mount();
    const grip = screen.getByRole('separator', { name: 'Resize run drawer' });
    // A 5px strip has nowhere to write, so the tooltip is the only place the
    // gesture is discoverable at all.
    expect(grip).toHaveAttribute('title', expect.stringContaining('double-click'));
    fireEvent.doubleClick(grip);
    expect(props.onResetLayout).toHaveBeenCalled();
  });
});
