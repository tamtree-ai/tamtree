import { fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { CaseScopeBand } from './CaseScopeBand';

const props = { caseName: 'Ada, as it ran', caseId: 'c1', onKeep: vi.fn(), onRelease: vi.fn(), saving: false, error: null };

describe('CaseScopeBand', () => {
  beforeEach(() => sessionStorage.clear());

  it('says the workflow’s settings are in use, as a slim neutral row', () => {
    render(<CaseScopeBand {...props} kept={false} />);
    const band = screen.getByTestId('case-scope-band');
    expect(band).toHaveAttribute('data-tone', 'neutral');
    expect(band).toHaveTextContent('Uses the workflow’s settings');
    expect(screen.getByRole('switch')).not.toBeChecked();
  });

  it('the switch keeps and releases the step’s settings', () => {
    const onKeep = vi.fn();
    const onRelease = vi.fn();
    const { rerender } = render(<CaseScopeBand {...props} kept={false} onKeep={onKeep} onRelease={onRelease} />);
    fireEvent.click(screen.getByRole('switch'));
    expect(onKeep).toHaveBeenCalled();
    rerender(<CaseScopeBand {...props} kept onKeep={onKeep} onRelease={onRelease} />);
    expect(screen.getByTestId('case-scope-band')).toHaveAttribute('data-tone', 'info');
    fireEvent.click(screen.getByRole('switch'));
    expect(onRelease).toHaveBeenCalled();
  });

  it('hides for the case and stays hidden', () => {
    const { unmount } = render(<CaseScopeBand {...props} kept={false} />);
    fireEvent.click(screen.getByRole('button', { name: 'Hide this' }));
    expect(screen.queryByTestId('case-scope-band')).toBeNull();
    unmount();
    render(<CaseScopeBand {...props} kept={false} />);
    expect(screen.queryByTestId('case-scope-band')).toBeNull();
  });

  it('a refusal shows even when hidden', () => {
    sessionStorage.setItem('tamtree.case-band.hidden.c1', '1');
    render(<CaseScopeBand {...props} kept={false} error="Could not save" />);
    expect(screen.getByTestId('case-scope-band')).toHaveTextContent('Could not save');
  });
});
