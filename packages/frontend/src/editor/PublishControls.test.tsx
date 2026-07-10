import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { PublishControls, type PublishControlsProps } from './PublishControls';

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

describe('PublishControls', () => {
  it('shows Draft and keeps the Active toggle disabled before the first publish', () => {
    mount();
    expect(screen.getByText('Draft')).toBeInTheDocument();
    expect(screen.getByRole('switch', { name: 'Active' })).toBeDisabled();
  });

  it('shows the published version and enables the toggle after publish', () => {
    mount({ publishedVersion: 3 });
    expect(screen.getByText('v3')).toBeInTheDocument();
    expect(screen.getByRole('switch', { name: 'Active' })).toBeEnabled();
  });

  it('publishes on click', () => {
    const props = mount();
    fireEvent.click(screen.getByRole('button', { name: 'Publish' }));
    expect(props.onPublish).toHaveBeenCalledTimes(1);
  });

  it('toggles activation with the next state', () => {
    const props = mount({ publishedVersion: 1, isActive: false });
    fireEvent.click(screen.getByRole('switch', { name: 'Active' }));
    expect(props.onToggleActive).toHaveBeenCalledWith(true);
  });

  it('reflects the active state on the switch', () => {
    mount({ publishedVersion: 1, isActive: true });
    expect(screen.getByRole('switch', { name: 'Active' })).toBeChecked();
  });

  it('shows a running-gate chip and disables Publish + Active while gating', () => {
    mount({ publishedVersion: 1, isActive: false, publishStatus: 'pending_gate' });
    expect(screen.getByText('Gate running…')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Gating…' })).toBeDisabled();
    expect(screen.getByRole('switch', { name: 'Active' })).toBeDisabled();
  });

  it('shows a blocked chip when the last publish failed its gate', () => {
    mount({ publishedVersion: 0, publishStatus: 'blocked' });
    expect(screen.getByText('Gate blocked')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Publish' })).toBeEnabled();
  });
});
