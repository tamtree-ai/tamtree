import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { CodeEditor } from './CodeEditor';

describe('CodeEditor', () => {
  it('renders a CodeMirror editor showing the initial value', () => {
    render(<CodeEditor language="python" value="x = 1" onChange={vi.fn()} />);
    const host = screen.getByTestId('code-editor');
    expect(host.querySelector('.cm-editor')).not.toBeNull();
    expect(host.textContent).toContain('x = 1');
  });

  it('syncs an external value change into the document and reports it via onChange', () => {
    const onChange = vi.fn();
    const { rerender } = render(
      <CodeEditor language="python" value="x = 1" onChange={onChange} />,
    );
    rerender(<CodeEditor language="python" value="x = 2" onChange={onChange} />);
    expect(screen.getByTestId('code-editor').textContent).toContain('x = 2');
    // The doc change flows back through the update listener (the same path a
    // keystroke takes) — the round-trip the ParamPanel relies on.
    expect(onChange).toHaveBeenCalledWith('x = 2');
  });

  it('swaps the language extension without losing the document', () => {
    const { rerender } = render(
      <CodeEditor language="python" value="const a = 1" onChange={vi.fn()} />,
    );
    rerender(<CodeEditor language="javascript" value="const a = 1" onChange={vi.fn()} />);
    expect(screen.getByTestId('code-editor').textContent).toContain('const a = 1');
  });

  it('renders read-only when asked', () => {
    render(<CodeEditor language="python" value="x = 1" onChange={vi.fn()} readOnly />);
    const content = screen.getByTestId('code-editor').querySelector('.cm-content');
    expect(content?.getAttribute('contenteditable')).toBe('false');
  });
});
