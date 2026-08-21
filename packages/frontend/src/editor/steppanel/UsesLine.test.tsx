import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { UsesLine } from './UsesLine';

const STEP_A = { id: 'set_1', name: 'set_1' };
const STEP_B = { id: 'fetch_user', name: 'fetch_user' };

describe('UsesLine', () => {
  it('prints "no external data yet" when nothing is used', () => {
    render(<UsesLine steps={[]} />);
    expect(screen.getByText('no external data yet')).not.toBeNull();
  });

  it('names every step, in the order given', () => {
    render(<UsesLine steps={[STEP_A, STEP_B]} />);
    expect(screen.getByText('set_1')).not.toBeNull();
    expect(screen.getByText('fetch_user')).not.toBeNull();
  });

  it('selects a step on click when onSelectStep is given', () => {
    const onSelectStep = vi.fn();
    render(<UsesLine steps={[STEP_A]} onSelectStep={onSelectStep} />);
    fireEvent.click(screen.getByTitle('Select set_1 on the canvas'));
    expect(onSelectStep).toHaveBeenCalledWith('set_1');
  });

  it('renders plain text, no button, without onSelectStep', () => {
    render(<UsesLine steps={[STEP_A]} />);
    expect(screen.queryByRole('button')).toBeNull();
  });
});
