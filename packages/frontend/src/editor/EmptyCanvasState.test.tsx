import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { EmptyCanvasState } from './EmptyCanvasState';

describe('EmptyCanvasState', () => {
  it('asks the question and offers the one action that answers it', () => {
    const onAddStep = vi.fn();
    render(<EmptyCanvasState onAddStep={onAddStep} />);
    expect(screen.getByRole('heading', { name: /What are you trying to build/ })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Add the first step/ }));
    expect(onAddStep).toHaveBeenCalled();
  });

  it('names the shortcut, so the palette is discoverable at all', () => {
    render(<EmptyCanvasState onAddStep={vi.fn()} />);
    expect(screen.getByText('⌘K')).toBeInTheDocument();
  });

  /* It is a prompt, not a modal: the canvas underneath still pans and zooms,
     because a canvas you cannot move feels broken rather than empty. */
  it('lets the pointer through to the canvas behind it', () => {
    const { container } = render(<EmptyCanvasState onAddStep={vi.fn()} />);
    expect(container.firstElementChild).toHaveClass('pointer-events-none');
    expect(screen.getByRole('button', { name: /Add the first step/ }).closest('div')).toHaveClass(
      'pointer-events-auto',
    );
  });
});
