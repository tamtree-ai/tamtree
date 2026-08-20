import { fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { CODE_DEFAULT_PX, CODE_MAX_PX } from './code-layout';
import { CodePane, caretLabel } from './CodePane';

function pane(props: Partial<Parameters<typeof CodePane>[0]> = {}) {
  return render(
    <CodePane language="python" value="x = 1" onChange={() => {}} {...props} />,
  );
}

beforeEach(() => {
  localStorage.clear();
});

describe('caretLabel', () => {
  it('counts from 1, the way a traceback does', () => {
    expect(caretLabel({ line: 1, col: 1 })).toBe('Ln 1, Col 1');
    expect(caretLabel({ line: 14, col: 7 })).toBe('Ln 14, Col 7');
  });
});

describe('CodePane', () => {
  it('says where the caret is and what language this is', () => {
    pane();
    expect(screen.getByTestId('code-caret')).toHaveTextContent('Ln 1, Col 1');
    expect(screen.getByText('Python')).toBeInTheDocument();
  });

  it('prints the last run, and nothing at all before there has been one', () => {
    const { rerender } = pane();
    expect(screen.queryByText(/Ran in/)).not.toBeInTheDocument();
    rerender(
      <CodePane language="python" value="x = 1" onChange={() => {}} lastRun="Ran in 12 ms · 3 items" />,
    );
    expect(screen.getByText('Ran in 12 ms · 3 items')).toBeInTheDocument();
  });

  it('starts with soft wrap off', () => {
    // C3's default, and the reason for it: a wrapped line breaks the count a
    // traceback's "line 14" asks the reader to make.
    pane();
    expect(screen.getByRole('button', { name: 'Soft wrap' })).toHaveAttribute(
      'aria-pressed',
      'false',
    );
  });

  it('toggles soft wrap without leaving the panel', () => {
    pane();
    const toggle = screen.getByRole('button', { name: 'Soft wrap' });
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute('aria-pressed', 'false');
  });

  it('opens at the remembered height, clamped to the drag bounds', () => {
    localStorage.setItem('tamtree.editor.code-h', '9000');
    const { container } = pane();
    const sized = container.querySelector('[style*="height"]');
    expect(sized).toHaveStyle({ height: `${CODE_MAX_PX}px` });
  });

  it('forgets the remembered height on a double-click of the grip', () => {
    // Forgotten rather than overwritten with the default: "never dragged" and
    // "dragged to exactly 240" are different states, and a reset leaves the
    // first (`editor-prefs.ts`).
    localStorage.setItem('tamtree.editor.code-h', '520');
    const { container } = pane();
    fireEvent.doubleClick(screen.getByRole('separator', { name: 'Resize the code editor' }));
    expect(localStorage.getItem('tamtree.editor.code-h')).toBeNull();
    expect(container.querySelector('[style*="height"]')).toHaveStyle({
      height: `${CODE_DEFAULT_PX}px`,
    });
  });

  it('offers the workspace only where there is one to open', () => {
    const onOpenWorkspace = vi.fn();
    const { rerender } = pane({ onOpenWorkspace });
    fireEvent.click(screen.getByRole('button', { name: 'Open the code workspace' }));
    expect(onOpenWorkspace).toHaveBeenCalled();

    rerender(<CodePane language="python" value="x = 1" onChange={() => {}} />);
    expect(
      screen.queryByRole('button', { name: 'Open the code workspace' }),
    ).not.toBeInTheDocument();
  });
});

describe('CodePane — the variables picker (B2)', () => {
  const VARS = [
    { name: 'retries', type: 'number' as const, default: 3, description: 'Attempts left' },
  ];

  it('inserts the accessor at the caret, through the editor handle', async () => {
    const onChange = vi.fn();
    render(
      <CodePane language="python" value="" onChange={onChange} variables={VARS} />,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Insert a flow variable' }));
    fireEvent.click(await screen.findByRole('button', { name: /retries/ }));
    // The point of the whole batch: what lands is runnable code, not a name the
    // author still has to wrap by hand.
    expect(onChange).toHaveBeenCalledWith('variables["retries"]');
  });

  it('shows the picker for a flow with no variables, and offers the way to declare one', async () => {
    const onEditVariables = vi.fn();
    render(
      <CodePane
        language="python"
        value=""
        onChange={() => {}}
        variables={[]}
        onEditVariables={onEditVariables}
      />,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Insert a flow variable' }));
    // Hiding it here is what makes the feature undiscoverable — the empty state
    // is the only thing that teaches a first-time author variables exist.
    expect(await screen.findByText(/This flow has no variables/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Add one in Flow settings' }));
    expect(onEditVariables).toHaveBeenCalled();
  });
});
