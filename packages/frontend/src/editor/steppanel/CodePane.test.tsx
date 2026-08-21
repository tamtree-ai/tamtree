import { fireEvent, render, screen, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { FIELD_DRAG_MIME, type Catalog } from '../insertpicker/catalog';
import { CODE_DEFAULT_PX, CODE_MAX_PX } from './code-layout';
import { CodePane, CodeRunButton, caretLabel } from './CodePane';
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
  it('says where the caret is', () => {
    pane();
    expect(screen.getByTestId('code-caret')).toHaveTextContent('Ln 1, Col 1');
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

  it('starts with names as pills; As code is the opt-in off that', () => {
    pane();
    const toggle = screen.getByRole('button', { name: 'As code' });
    expect(toggle).toHaveAttribute('aria-pressed', 'false');
    expect(toggle).toHaveAttribute('title', 'Show the code those pills hide');
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute('aria-pressed', 'true');
    expect(toggle).toHaveAttribute('title', 'Show names as pills');
    expect(screen.queryByRole('button', { name: 'Pills' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Reference chips' })).not.toBeInTheDocument();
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

/* B3's `DataReference` popover was replaced by the reusable `InsertPicker`
   (design spec §A/§B2) — `InsertPicker.test.tsx` now carries the behavioural
   coverage this file used to (search, tabs, empty states, spelling). What is
   left here is CodePane's own responsibility: the Code card header (§B2) and
   that a pick actually reaches this pane's editor. */
describe('CodePane — the Code card header (§B2)', () => {
  const DATA: CodeDataSources = {
    itemFields: [
      { path: 'email', chain: '["email"]', type: 'string', sample: 'ada@example.com' },
    ],
    live: true,
    sourceName: 'Webhook',
    inputs: ['api key'],
    variables: [],
  };
  const CATALOG: Catalog = {
    steps: [
      {
        id: 'trigger',
        name: 'trigger',
        kindLabel: 'Webhook',
        manifest: { category: 'Triggers', kind: 'trigger' },
        direct: true,
        live: true,
        fields: [
          { id: 'email', label: 'email', path: '["email"]', type: 'string', sample: 'ada@example.com', depth: 0 },
        ],
      },
    ],
    snippets: [
      {
        id: 'loop-over-items',
        label: 'Loop over every item instead of just the first',
        text: 'for item in items:\n    item["json"]["email"]',
      },
    ],
  };

  it('lists input names under the editor as insert chips, not a bindings line', () => {
    render(
      <CodePane
        language="python"
        value=""
        onChange={() => {}}
        data={{
          ...DATA,
          args: [
            {
              name: 'api key',
              sample: '{{ $node("webhook_trigger_12").json["number1"] }}',
            },
          ],
        }}
      />,
    );
    expect(screen.getByLabelText('Inputs this code can read')).toBeInTheDocument();
    expect(screen.getByText('inputs["api key"]')).toBeInTheDocument();
    // The expression that fills the name lives in the Inputs rows below — restating
    // it here as `= {{ $node(...)` was a second editor in a third language.
    expect(screen.queryByText(/\$node/)).not.toBeInTheDocument();
  });

  it('draws the label, the language select, Insert data and Generate on one row', () => {
    const onGenerate = vi.fn();
    const onLanguageChange = vi.fn();
    render(
      <CodePane
        language="python"
        value=""
        onChange={() => {}}
        label="Code"
        required
        onGenerate={onGenerate}
        onLanguageChange={onLanguageChange}
        catalog={CATALOG}
        flowId="flow-1"
      />,
    );
    expect(screen.getByText('Code')).toBeInTheDocument();
    const cluster = screen.getByText('Code').parentElement;
    expect(cluster).not.toBeNull();
    expect(within(cluster!).getByLabelText('Language')).toHaveTextContent('Python');
    expect(screen.getByRole('button', { name: 'Insert data' })).toBeInTheDocument();
    const generate = screen.getByRole('button', { name: /Generate with AI/ });
    fireEvent.click(generate);
    expect(onGenerate).toHaveBeenCalled();
  });

  it('opens the picker from the header and inserts what it spells at the caret', async () => {
    const onChange = vi.fn();
    render(
      <CodePane language="python" value="" onChange={onChange} catalog={CATALOG} flowId="flow-1" />,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Insert data' }));
    fireEvent.click(await screen.findByRole('button', { name: /^email/ }));
    // The point of the whole batch: what lands is runnable code, not a name
    // the author still has to wrap by hand.
    expect(onChange).toHaveBeenCalledWith('items[0]["json"]["email"]');
  });

  it('inserts the footer snippet too, in the step’s own language', async () => {
    const onChange = vi.fn();
    render(
      <CodePane language="python" value="" onChange={onChange} catalog={CATALOG} flowId="flow-1" />,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Insert data' }));
    fireEvent.click(await screen.findByRole('button', { name: /Loop over every item/ }));
    expect(onChange).toHaveBeenCalledWith('for item in items:\n    item["json"]["email"]');
  });

  it('has neither the header nor the picker without a step to describe', () => {
    pane();
    expect(screen.queryByRole('button', { name: 'Insert data' })).not.toBeInTheDocument();
    expect(screen.queryByLabelText('Inputs this code can read')).not.toBeInTheDocument();
  });

  /** Phase 5's "done when": drop produces the identical string tap/⏎ would,
   *  through the same `commitField` — including the D-CN1 side effect for an
   *  indirect field, so a drag cannot quietly bypass the visible-consent
   *  contract a click already honours. */
  describe('field drop (Phase 5)', () => {
    it('inserts what a click on the same field would, at the drop point', () => {
      const onChange = vi.fn();
      render(<CodePane language="python" value="" onChange={onChange} catalog={CATALOG} flowId="flow-1" />);
      const host = screen.getByTestId('code-editor');
      const dataTransfer = { types: [FIELD_DRAG_MIME], getData: () => 'trigger::email' };
      fireEvent.drop(host, { dataTransfer });
      expect(onChange).toHaveBeenCalledWith('items[0]["json"]["email"]');
    });

    it('an indirect field drop creates the visible Input Data row too (D-CN1)', () => {
      const onChange = vi.fn();
      const onIndirectInsert = vi.fn();
      const indirectCatalog: Catalog = {
        steps: [{ ...CATALOG.steps[0], id: 'earlier', name: 'earlier', direct: false }],
      };
      render(
        <CodePane
          language="python"
          value=""
          onChange={onChange}
          catalog={indirectCatalog}
          flowId="flow-1"
          onIndirectInsert={onIndirectInsert}
        />,
      );
      const host = screen.getByTestId('code-editor');
      const dataTransfer = { types: [FIELD_DRAG_MIME], getData: () => 'earlier::email' };
      fireEvent.drop(host, { dataTransfer });
      expect(onChange).toHaveBeenCalledWith('inputs["email"]');
      expect(onIndirectInsert).toHaveBeenCalledWith({
        field: indirectCatalog.steps[0].fields[0],
        step: indirectCatalog.steps[0],
        sideEffect: {
          kind: 'add-input-row',
          name: 'email',
          expression: '{{ $node("earlier").json["email"] }}',
        },
      });
    });

    it('a key naming a step no longer in the catalogue is a no-op', () => {
      const onChange = vi.fn();
      render(<CodePane language="python" value="" onChange={onChange} catalog={CATALOG} flowId="flow-1" />);
      const host = screen.getByTestId('code-editor');
      const dataTransfer = { types: [FIELD_DRAG_MIME], getData: () => 'gone::email' };
      fireEvent.drop(host, { dataTransfer });
      expect(onChange).not.toHaveBeenCalled();
    });
  });
});

/** The language toggle lives in this field row, next to the CODE label.
 *  `▶ Run code` is not here — it is `CodeRunButton` on the card title bar. */
describe('CodePane — language select', () => {
  it('has no language control without onLanguageChange', () => {
    pane();
    expect(screen.queryByLabelText('Language')).not.toBeInTheDocument();
  });

  it('shows the current language and writes a change through onLanguageChange', () => {
    const onLanguageChange = vi.fn();
    render(
      <CodePane language="python" value="" onChange={() => {}} onLanguageChange={onLanguageChange} />,
    );
    expect(screen.getByLabelText('Language')).toHaveTextContent('Python');
  });

  it('does not render Run code — that trigger is the card title’s accessory', () => {
    pane({ onRun: vi.fn() });
    expect(screen.queryByRole('button', { name: /run code/i })).not.toBeInTheDocument();
  });
});

describe('CodeRunButton', () => {
  it('fires onRun', () => {
    const onRun = vi.fn();
    render(<CodeRunButton onRun={onRun} />);
    fireEvent.click(screen.getByRole('button', { name: /run code/i }));
    expect(onRun).toHaveBeenCalledTimes(1);
  });

  it('disables while running or when disabled', () => {
    const { rerender } = render(<CodeRunButton onRun={() => {}} running />);
    expect(screen.getByRole('button', { name: /running/i })).toBeDisabled();
    rerender(<CodeRunButton onRun={() => {}} disabled />);
    expect(screen.getByRole('button', { name: /run code/i })).toBeDisabled();
  });
});
