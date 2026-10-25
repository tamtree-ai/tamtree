import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { CanvasModeFrame, CanvasModeStrip } from './CanvasModeStrip';

describe('CanvasModeStrip', () => {
  it('says nothing on the plain draft — the normal state is not framed', () => {
    const { container } = render(
      <>
        <CanvasModeStrip mode={{ kind: 'draft' }} />
        <CanvasModeFrame mode={{ kind: 'draft' }} />
      </>,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it('names a viewed run as read-only and switches to the draft on its data', () => {
    const onEditWithData = vi.fn();
    const onDraft = vi.fn();
    render(
      <>
        <CanvasModeStrip
          mode={{ kind: 'run-view', runLabel: 'Run #99c43e', version: 'draft' }}
          onEditWithData={onEditWithData}
          onDraft={onDraft}
        />
        <CanvasModeFrame mode={{ kind: 'run-view', runLabel: 'Run #99c43e', version: 'draft' }} />
      </>,
    );
    expect(screen.getByTestId('canvas-mode-strip')).toHaveTextContent('Viewing Run #99c43e');
    expect(screen.getByText('draft as it ran')).toBeInTheDocument();
    expect(screen.getByText('Read-only')).toBeInTheDocument();
    expect(screen.getByTestId('canvas-mode-frame')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'As it ran' })).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click(screen.getByRole('button', { name: 'Edit with this data' }));
    expect(onEditWithData).toHaveBeenCalledOnce();
    fireEvent.click(screen.getByRole('button', { name: 'Exit to the draft' }));
    expect(onDraft).toHaveBeenCalledOnce();
  });

  it('says the draft is being edited, and which definition the run used (A4)', () => {
    const { rerender } = render(
      <CanvasModeStrip mode={{ kind: 'run-data', runLabel: 'Run #99c43e', version: 'v2' }} />,
    );
    expect(screen.getByText('Editing the draft · run used v2')).toBeInTheDocument();
    expect(screen.queryByText('Live edits')).toBeNull();

    rerender(<CanvasModeStrip mode={{ kind: 'run-data', runLabel: 'Run #99c43e', version: 'draft' }} />);
    expect(screen.getByText('Editing the draft · run used the draft')).toBeInTheDocument();

    // Before the run's record loads, nothing is claimed about what it used.
    rerender(<CanvasModeStrip mode={{ kind: 'run-data', runLabel: 'Run #99c43e', version: '' }} />);
    expect(screen.getByText('Editing the draft')).toBeInTheDocument();
  });

  it('names the test case the draft is tested with', () => {
    const onDraft = vi.fn();
    render(<CanvasModeStrip mode={{ kind: 'case', caseName: 'Ada, as it ran' }} onDraft={onDraft} />);
    expect(screen.getByText('Testing with “Ada, as it ran”')).toBeInTheDocument();
    // One face, so no switch — only the way out.
    expect(screen.queryByRole('group', { name: 'Canvas mode' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Exit to the draft' }));
    expect(onDraft).toHaveBeenCalledOnce();
  });
});
