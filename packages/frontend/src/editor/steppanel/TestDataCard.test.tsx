import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { TestDataCard } from './TestDataCard';

const box = () => screen.getByLabelText('Test data');
const openEditor = () =>
  fireEvent.click(screen.getByRole('button', { name: /Add test data|Change/ }));

describe('TestDataCard', () => {
  it('states what a run with no data means, rather than only that none is set', () => {
    render(<TestDataCard onChange={vi.fn()} />);

    expect(screen.getByText(/starts with no data/i)).toBeInTheDocument();
    expect(screen.getByText('Not set')).toBeInTheDocument();
  });

  it('saves the typed payload as one pinned item', () => {
    const onChange = vi.fn();
    render(<TestDataCard onChange={onChange} />);

    openEditor();
    fireEvent.change(box(), { target: { value: '{"topic": "the water cycle"}' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(onChange).toHaveBeenCalledWith([{ json: { topic: 'the water cycle' } }]);
  });

  it('opens the editor on the stored fixture, so Change edits rather than retypes', () => {
    render(<TestDataCard items={[{ json: { topic: 'erosion' } }]} onChange={vi.fn()} />);

    openEditor();
    expect(box()).toHaveValue('{\n  "topic": "erosion"\n}');
  });

  it('blocks save on broken JSON and names the problem', () => {
    const onChange = vi.fn();
    render(<TestDataCard onChange={onChange} />);

    openEditor();
    fireEvent.change(box(), { target: { value: '{"topic":' } });

    const save = screen.getByRole('button', { name: 'Save' });
    expect(save).toBeDisabled();
    expect(screen.getByText(/isn’t valid JSON yet/i)).toBeInTheDocument();
    fireEvent.click(save);
    expect(onChange).not.toHaveBeenCalled();
  });

  it('refuses a top-level list, and says where several items come from', () => {
    render(<TestDataCard onChange={vi.fn()} />);

    openEditor();
    fireEvent.change(box(), { target: { value: '[{"topic": "x"}]' } });

    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled();
    expect(screen.getByText(/from a previous run/i)).toBeInTheDocument();
  });

  it('saving an empty box clears the fixture — "run with no data" is a choice', () => {
    const onChange = vi.fn();
    render(<TestDataCard items={[{ json: { topic: 'erosion' } }]} onChange={onChange} />);

    openEditor();
    fireEvent.change(box(), { target: { value: '' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(onChange).toHaveBeenCalledWith(null);
  });

  it('shows the stored payload’s fields and its provenance without opening anything', () => {
    render(
      <TestDataCard items={[{ json: { topic: 'erosion', seats: 3 } }]} onChange={vi.fn()} />,
    );

    expect(screen.getByText('topic')).toBeInTheDocument();
    expect(screen.getByText('erosion')).toBeInTheDocument();
    expect(screen.getByText('Entered by hand')).toBeInTheDocument();
    // The lifetime sentence: saved with the draft, never used in production.
    expect(screen.getByText(/saved with this draft/i)).toBeInTheDocument();
  });

  it('clears the fixture', () => {
    const onChange = vi.fn();
    render(<TestDataCard items={[{ json: { topic: 'erosion' } }]} onChange={onChange} />);

    fireEvent.click(screen.getByRole('button', { name: /Clear/ }));
    expect(onChange).toHaveBeenCalledWith(null);
  });

  it('offers no edit controls when the panel cannot persist an edit', () => {
    render(<TestDataCard items={[{ json: { topic: 'erosion' } }]} />);

    expect(screen.queryByRole('button', { name: /Change/ })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Clear/ })).not.toBeInTheDocument();
    expect(screen.getByText('topic')).toBeInTheDocument();
  });

  it('says a multi-item fixture only sends its first item, rather than dropping the rest silently', () => {
    render(
      <TestDataCard
        items={[{ json: { n: 1 } }, { json: { n: 2 } }]}
        onChange={vi.fn()}
      />,
    );

    expect(screen.getByText(/holds 2 items/i)).toBeInTheDocument();
  });
});

describe('the typed test-data form (T3.6, moved from the dialog)', () => {
  const RICH = {
    type: 'object',
    properties: {
      topic: { type: 'string', examples: ['the water cycle'] },
      seats: { type: 'integer' },
      urgent: { type: 'boolean' },
      meta: { type: 'object' },
    },
    required: ['topic'],
  };

  const openRich = (items?: { json: Record<string, unknown> }[]) => {
    render(<TestDataCard items={items} schema={RICH} onChange={vi.fn()} />);
    openEditor();
  };

  it('renders a declared shape as controls, not a textarea', () => {
    openRich();

    expect(screen.getByLabelText('topic')).toHaveAttribute('type', 'text');
    expect(screen.getByLabelText('seats')).toHaveAttribute('type', 'number');
    expect(screen.getByLabelText('urgent')).toHaveAttribute('type', 'checkbox');
    expect(screen.queryByLabelText('Test data')).not.toBeInTheDocument();
    // The author's own example is the placeholder — nobody has to guess.
    expect(screen.getByLabelText('topic')).toHaveAttribute('placeholder', 'the water cycle');
  });

  it('builds the payload from the controls, typed', () => {
    const onChange = vi.fn();
    render(<TestDataCard schema={RICH} onChange={onChange} />);
    openEditor();

    fireEvent.change(screen.getByLabelText('topic'), { target: { value: 'erosion' } });
    fireEvent.change(screen.getByLabelText('seats'), { target: { value: '3' } });
    fireEvent.click(screen.getByLabelText('urgent'));
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(onChange).toHaveBeenCalledWith([
      { json: { topic: 'erosion', seats: 3, urgent: true } },
    ]);
  });

  it('keeps the fields and the JSON view the same document', () => {
    openRich();

    fireEvent.change(screen.getByLabelText('topic'), { target: { value: 'erosion' } });
    fireEvent.click(screen.getByRole('button', { name: 'JSON' }));
    expect(box()).toHaveValue('{\n  "topic": "erosion"\n}');

    fireEvent.change(box(), { target: { value: '{"topic": "deltas", "seats": 2}' } });
    fireEvent.click(screen.getByRole('button', { name: 'Fields' }));
    expect(screen.getByLabelText('topic')).toHaveValue('deltas');
    expect(screen.getByLabelText('seats')).toHaveValue(2);
  });

  it('leaves keys the schema never mentioned alone', () => {
    // A declaration is descriptive (P12.2 TR10e): a payload may carry more than
    // it promises, and editing a declared field must not drop the rest.
    const onChange = vi.fn();
    render(
      <TestDataCard
        items={[{ json: { topic: 'erosion', trace_id: 'abc' } }]}
        schema={RICH}
        onChange={onChange}
      />,
    );
    openEditor();

    fireEvent.change(screen.getByLabelText('topic'), { target: { value: 'deltas' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(onChange).toHaveBeenCalledWith([{ json: { topic: 'deltas', trace_id: 'abc' } }]);
  });

  it('sends the reader to the JSON view when the payload no longer parses', () => {
    openRich();

    fireEvent.click(screen.getByRole('button', { name: 'JSON' }));
    fireEvent.change(box(), { target: { value: '{"a":' } });
    fireEvent.click(screen.getByRole('button', { name: 'Fields' }));

    expect(screen.getByText(/Fix it on the JSON view/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled();
  });

  it('takes an object field as JSON', () => {
    const onChange = vi.fn();
    render(<TestDataCard schema={RICH} onChange={onChange} />);
    openEditor();

    fireEvent.change(screen.getByLabelText('meta'), { target: { value: '{"source":"api"}' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(onChange).toHaveBeenCalledWith([{ json: { meta: { source: 'api' } } }]);
  });

  it('says why there is a box and not a form when nothing is declared', () => {
    render(<TestDataCard onChange={vi.fn()} />);
    openEditor();

    expect(screen.getByText(/hasn’t described its fields yet/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Fields' })).not.toBeInTheDocument();
  });
});
