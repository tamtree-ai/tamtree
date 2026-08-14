import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { PublishControls, publishStateChip, type PublishControlsProps } from './PublishControls';

function mount(overrides: Partial<PublishControlsProps> = {}) {
  const props: PublishControlsProps = {
    publishedVersion: 0,
    isActive: false,
    publishPending: false,
    togglePending: false,
    onPublish: vi.fn(),
    onToggleActive: vi.fn(),
    ...overrides,
  };
  render(<PublishControls {...props} />);
  return props;
}

/** T4.2: Active and Version history moved behind the cluster's ▾ half, so a
 *  test that wants them has to open it the way a user does. */
function openMenu() {
  // Radix opens a DropdownMenu on pointerdown, not click — the same helper the
  // page tests use (`FlowsPage.test.tsx`).
  fireEvent.pointerDown(screen.getByRole('button', { name: /Open publish options/ }), {
    button: 0,
    pointerType: 'mouse',
  });
}

describe('PublishControls', () => {
  it('shows Draft and keeps the Active toggle disabled before the first publish', () => {
    mount();
    // The state is on the trigger itself, readable without opening anything.
    expect(screen.getByRole('button', { name: /Workflow state: Draft/ })).toBeInTheDocument();
    openMenu();
    expect(screen.getByRole('switch', { name: 'Active' })).toBeDisabled();
  });

  it('shows the published version and enables the toggle after publish', () => {
    mount({ publishedVersion: 3 });
    expect(screen.getByRole('button', { name: /Workflow state: v3/ })).toBeInTheDocument();
    openMenu();
    expect(screen.getByRole('switch', { name: 'Active' })).toBeEnabled();
  });

  it('publishes on click', () => {
    const props = mount();
    fireEvent.click(screen.getByRole('button', { name: 'Publish' }));
    expect(props.onPublish).toHaveBeenCalledTimes(1);
  });

  it('toggles activation with the next state', () => {
    const props = mount({ publishedVersion: 1, isActive: false });
    openMenu();
    fireEvent.click(screen.getByRole('switch', { name: 'Active' }));
    expect(props.onToggleActive).toHaveBeenCalledWith(true);
  });

  it('reflects the active state on the switch', () => {
    mount({ publishedVersion: 1, isActive: true });
    openMenu();
    expect(screen.getByRole('switch', { name: 'Active' })).toBeChecked();
  });

  it('marks an active workflow on the trigger, so "is this live?" needs no click', () => {
    mount({ publishedVersion: 1, isActive: true });
    expect(screen.getByRole('img', { name: 'Active' })).toBeInTheDocument();
  });

  it('shows a running-gate chip and disables Publish + Active while gating', () => {
    mount({ publishedVersion: 1, isActive: false, publishStatus: 'pending_gate' });
    expect(
      screen.getByRole('button', { name: /Workflow state: Gate running…/ }),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Gating…' })).toBeDisabled();
    openMenu();
    expect(screen.getByRole('switch', { name: 'Active' })).toBeDisabled();
  });

  it('shows a blocked chip when the last publish failed its gate', () => {
    mount({ publishedVersion: 0, publishStatus: 'blocked' });
    expect(
      screen.getByRole('button', { name: /Workflow state: Gate blocked/ }),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Publish' })).toBeEnabled();
  });

  it('offers version history from the cluster when the caller has a dialog', () => {
    const onOpenHistory = vi.fn();
    mount({ onOpenHistory });
    openMenu();
    fireEvent.click(screen.getByRole('menuitem', { name: 'Version history…' }));
    expect(onOpenHistory).toHaveBeenCalledTimes(1);
  });

  it('omits version history for a caller that has none', () => {
    mount();
    openMenu();
    expect(screen.queryByRole('menuitem', { name: 'Version history…' })).not.toBeInTheDocument();
  });
});

describe('publishStateChip', () => {
  it('prefers gate state over the published version', () => {
    expect(publishStateChip(4, 'pending_gate').text).toBe('Gate running…');
    expect(publishStateChip(4, 'blocked').text).toBe('Gate blocked');
  });

  it('falls back to the version, then to Draft', () => {
    expect(publishStateChip(4, 'idle').text).toBe('v4');
    expect(publishStateChip(0, 'idle').text).toBe('Draft');
  });
});
