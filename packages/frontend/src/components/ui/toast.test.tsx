import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { ToastProvider, useToast } from './toast';

function Trigger({ onUndo }: { onUndo: () => void }) {
  const { toast } = useToast();
  return (
    <button type="button" onClick={() => toast('Deleted step seed', 'info', { action: { label: 'Undo', onClick: onUndo } })}>
      go
    </button>
  );
}

describe('toast action', () => {
  it('runs the action and dismisses the toast', () => {
    const onUndo = vi.fn();
    render(
      <ToastProvider>
        <Trigger onUndo={onUndo} />
      </ToastProvider>,
    );
    fireEvent.click(screen.getByRole('button', { name: 'go' }));
    expect(screen.getByText('Deleted step seed')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Undo' }));
    expect(onUndo).toHaveBeenCalledOnce();
    expect(screen.queryByText('Deleted step seed')).not.toBeInTheDocument();
  });
});
