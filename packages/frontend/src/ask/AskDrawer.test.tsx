import { fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';
import { describe, expect, it, vi } from 'vitest';

import { AskDrawer } from './AskDrawer';

describe('AskDrawer', () => {
  it('renders nothing when closed', () => {
    render(<AskDrawer isOpen={false} onClose={vi.fn()} />);
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('opens with the coming-soon line and nothing else — no thread, no input', () => {
    render(<AskDrawer isOpen onClose={vi.fn()} />);

    const dialog = screen.getByRole('dialog', { name: 'Ask about Tamtree' });
    expect(dialog.getAttribute('aria-modal')).toBe('false'); // non-modal, per E1's contract
    expect(screen.getByText('Ask is coming soon.')).toBeTruthy();
    expect(screen.queryByRole('textbox')).toBeNull();
    expect(screen.queryByRole('button', { name: 'Send' })).toBeNull();
  });

  it('closes on Escape', () => {
    const onClose = vi.fn();
    render(<AskDrawer isOpen onClose={onClose} />);

    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('closes on a scrim click, not on a click inside the panel', () => {
    const onClose = vi.fn();
    render(<AskDrawer isOpen onClose={onClose} />);

    fireEvent.click(screen.getByRole('dialog'));
    expect(onClose).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole('presentation'));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('closes on the Close button', () => {
    const onClose = vi.fn();
    render(<AskDrawer isOpen onClose={onClose} />);

    fireEvent.click(screen.getByRole('button', { name: 'Close' }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('moves focus into the panel on open and restores it on close', () => {
    render(<AskDrawerHarness />);

    const opener = screen.getByRole('button', { name: 'Open' });
    opener.focus();
    expect(document.activeElement).toBe(opener);

    fireEvent.click(opener);
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Close' }));

    fireEvent.click(screen.getByRole('button', { name: 'Close' }));
    expect(document.activeElement).toBe(opener);
  });
});

// Exercises the real open→close focus-restore cycle, which needs the opener
// itself to be the focused element when the drawer mounts (AskDrawer is
// stateless — the open/close state has to live above it, same as any real
// caller like AiSummary's chips).
function AskDrawerHarness() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button onClick={() => setOpen(true)}>Open</button>
      <AskDrawer isOpen={open} onClose={() => setOpen(false)} />
    </>
  );
}
