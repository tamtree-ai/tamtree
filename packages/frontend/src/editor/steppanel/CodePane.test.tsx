import { fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { CODE_DEFAULT_PX, CODE_MAX_PX } from './code-layout';
import { CodePane, caretLabel } from './CodePane';
import type { CodeDataSources } from './code-data';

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

describe('CodePane — the data picker (B3)', () => {
  const DATA: CodeDataSources = {
    itemFields: [
      { path: 'email', chain: '["email"]', type: 'string', sample: 'ada@example.com' },
    ],
    live: true,
    sourceName: 'Webhook',
    inputs: ['api key'],
    variables: [{ name: 'retries', type: 'number', default: 3, description: 'Attempts left' }],
  };
  const EMPTY: CodeDataSources = { itemFields: [], live: false, inputs: [], variables: [] };

  const open = async (data: CodeDataSources, props = {}) => {
    const onChange = vi.fn();
    render(
      <CodePane language="python" value="" onChange={onChange} data={data} {...props} />,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Insert data your code can read' }));
    await screen.findByText('Incoming items');
    return onChange;
  };

  it('names all four bindings above the editor, including the assign form', () => {
    render(<CodePane language="python" value="" onChange={() => {}} data={DATA} />);
    // The sentence Phase 1 exists for. `items` on both sides of it: the read an
    // author guesses wrong, and the assign they cannot discover by experiment.
    expect(screen.getByText('items[0]["field"]')).toBeInTheDocument();
    expect(screen.getByText('inputs["name"]')).toBeInTheDocument();
    expect(screen.getByText('variables["name"]')).toBeInTheDocument();
    expect(screen.getByText('items = [...]')).toBeInTheDocument();
  });

  it('offers all three bindings, and inserts code that runs', async () => {
    const onChange = await open(DATA);
    expect(screen.getByText('Inputs')).toBeInTheDocument();
    expect(screen.getByText('Variables')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /^email/ }));
    // The point of the whole batch: what lands is runnable code, not a name the
    // author still has to wrap by hand — and `items`, the binding that had no
    // affordance anywhere in the product before this.
    expect(onChange).toHaveBeenCalledWith('items[0]["email"]');
  });

  it('inserts the loop form too, in the step’s own language', async () => {
    const onChange = await open(DATA);
    fireEvent.click(screen.getByRole('button', { name: /Loop over every item/ }));
    // `items[0]` is right while you are writing and wrong on the second item,
    // silently. Offering only the convenient half is how a product teaches a bug.
    expect(onChange).toHaveBeenCalledWith('for item in items:\n    item["email"]');
  });

  it('brackets an input key a property accessor could not carry', async () => {
    const onChange = await open(DATA);
    fireEvent.click(screen.getByRole('button', { name: /api key/ }));
    expect(onChange).toHaveBeenCalledWith('inputs["api key"]');
  });

  it('inserts a variable accessor, as B2 did', async () => {
    const onChange = await open(DATA);
    fireEvent.click(screen.getByRole('button', { name: /retries/ }));
    expect(onChange).toHaveBeenCalledWith('variables["retries"]');
  });

  it('shows every empty group, and the way out of each', async () => {
    const onEditVariables = vi.fn();
    const onAddInput = vi.fn();
    await open(EMPTY, { onEditVariables, onAddInput });
    // Warn, don't hide: hiding a group here is what makes the binding
    // undiscoverable, and the empty state is the only thing that teaches a
    // first-time author it exists at all.
    expect(screen.getByText(/Nothing is wired into this step yet/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Add one in the Inputs card' })).toBeInTheDocument();
    // Picking closes the popover, so the two ways out are exercised one per
    // render rather than both from one open.
    fireEvent.click(screen.getByRole('button', { name: 'Add one in Flow settings' }));
    expect(onEditVariables).toHaveBeenCalled();
    expect(onAddInput).not.toHaveBeenCalled();
  });

  it('adds an Input row from the empty state, without leaving the editor', async () => {
    const onAddInput = vi.fn();
    await open(EMPTY, { onAddInput });
    fireEvent.click(screen.getByRole('button', { name: 'Add one in the Inputs card' }));
    expect(onAddInput).toHaveBeenCalled();
  });

  it('says a declared shape is a promise, not a reading', async () => {
    await open({ ...DATA, live: false });
    expect(screen.getByText(/Webhook says it sends/)).toBeInTheDocument();
  });

  it('has neither picker nor bindings line without a step to describe', () => {
    pane();
    expect(
      screen.queryByRole('button', { name: 'Insert data your code can read' }),
    ).not.toBeInTheDocument();
    expect(screen.queryByText('items = [...]')).not.toBeInTheDocument();
  });
});
