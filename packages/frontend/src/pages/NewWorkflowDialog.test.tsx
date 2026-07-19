import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { NewWorkflowDialog } from './NewWorkflowDialog';

function setup(overrides: Partial<Parameters<typeof NewWorkflowDialog>[0]> = {}) {
  const props = {
    kind: 'pipeline' as const,
    onKindChange: vi.fn(),
    onCreate: vi.fn(),
    onClose: vi.fn(),
    creating: false,
    ...overrides,
  };
  const { container } = render(<NewWorkflowDialog {...props} />);
  return { props, container };
}

afterEach(() => vi.clearAllMocks());

describe('NewWorkflowDialog', () => {
  it('renders the pipeline selection', () => {
    const { container } = setup({ kind: 'pipeline' });
    expect(container.firstChild).toMatchSnapshot();
  });

  it('renders the crew selection', () => {
    const { container } = setup({ kind: 'crew' });
    expect(container.firstChild).toMatchSnapshot();
  });

  it('marks the selected card and previews both kinds', () => {
    setup({ kind: 'crew' });
    expect(screen.getByRole('button', { name: /AI crew/ })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    expect(screen.getByRole('button', { name: /Step by step/ })).toHaveAttribute(
      'aria-pressed',
      'false',
    );
    // Each card carries a mini-canvas thumbnail (inline SVG, no images).
    expect(document.querySelectorAll('svg')).toHaveLength(2);
    // The composition hint is present so the choice reads as non-final.
    expect(screen.getByText(/combine them later/i)).toBeInTheDocument();
  });

  it('keeps the journey.spec button names and drives the callbacks', () => {
    const { props } = setup();
    fireEvent.click(screen.getByRole('button', { name: 'Create & open canvas' }));
    expect(props.onCreate).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole('button', { name: /Step by step/ }));
    expect(props.onKindChange).toHaveBeenCalledWith('pipeline');
  });
});
