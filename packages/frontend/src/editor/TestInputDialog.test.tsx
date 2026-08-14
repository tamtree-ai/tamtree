import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { TestInputDialog } from './TestInputDialog';

const box = () => screen.getByLabelText('Test input payload');

describe('TestInputDialog', () => {
  it('hands the typed payload back on save', () => {
    const onSave = vi.fn();
    render(<TestInputDialog value="" onClose={vi.fn()} onSave={onSave} />);

    fireEvent.change(box(), { target: { value: '{"topic": "the water cycle"}' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(onSave).toHaveBeenCalledWith('{"topic": "the water cycle"}');
  });

  it('opens on the payload it was given, so reopening edits rather than retypes', () => {
    render(<TestInputDialog value='{"topic": "erosion"}' onClose={vi.fn()} onSave={vi.fn()} />);
    expect(box()).toHaveValue('{"topic": "erosion"}');
  });

  it('blocks save on broken JSON and names the problem', () => {
    const onSave = vi.fn();
    render(<TestInputDialog value="" onClose={vi.fn()} onSave={onSave} />);

    fireEvent.change(box(), { target: { value: '{"topic":' } });

    const save = screen.getByRole('button', { name: 'Save' });
    expect(save).toBeDisabled();
    expect(screen.getByText(/isn’t valid JSON yet/i)).toBeInTheDocument();
    fireEvent.click(save);
    expect(onSave).not.toHaveBeenCalled();
  });

  it('blocks a list — the payload is one object', () => {
    render(<TestInputDialog value="" onClose={vi.fn()} onSave={vi.fn()} />);

    fireEvent.change(box(), { target: { value: '[{"topic": "x"}]' } });

    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled();
    expect(screen.getByText(/has to be a JSON object/i)).toBeInTheDocument();
  });

  it('saves an empty box — that means "run with no payload"', () => {
    const onSave = vi.fn();
    render(<TestInputDialog value='{"topic": "erosion"}' onClose={vi.fn()} onSave={onSave} />);

    fireEvent.change(box(), { target: { value: '' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(onSave).toHaveBeenCalledWith('');
  });

  it('says the trigger has described nothing, rather than showing an empty form', () => {
    render(<TestInputDialog value="" onClose={vi.fn()} onSave={vi.fn()} />);
    expect(screen.getByText(/hasn’t described its fields yet/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Fields' })).not.toBeInTheDocument();
  });
});

describe('the typed payload form (T3.6)', () => {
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

  it('renders a declared shape as controls, not a textarea', () => {
    render(<TestInputDialog value="" schema={RICH} onClose={vi.fn()} onSave={vi.fn()} />);

    expect(screen.getByLabelText('topic')).toHaveAttribute('type', 'text');
    expect(screen.getByLabelText('seats')).toHaveAttribute('type', 'number');
    expect(screen.getByLabelText('urgent')).toHaveAttribute('type', 'checkbox');
    expect(screen.queryByLabelText('Test input payload')).not.toBeInTheDocument();
    // The author's own example is the placeholder — nobody has to guess.
    expect(screen.getByLabelText('topic')).toHaveAttribute('placeholder', 'the water cycle');
  });

  it('builds the payload from the controls, typed', () => {
    const onSave = vi.fn();
    render(<TestInputDialog value="" schema={RICH} onClose={vi.fn()} onSave={onSave} />);

    fireEvent.change(screen.getByLabelText('topic'), { target: { value: 'erosion' } });
    fireEvent.change(screen.getByLabelText('seats'), { target: { value: '3' } });
    fireEvent.click(screen.getByLabelText('urgent'));
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(JSON.parse(onSave.mock.calls[0][0] as string)).toEqual({
      topic: 'erosion',
      seats: 3,
      urgent: true,
    });
  });

  it('keeps the form and the JSON tab the same document', () => {
    render(<TestInputDialog value="" schema={RICH} onClose={vi.fn()} onSave={vi.fn()} />);

    fireEvent.change(screen.getByLabelText('topic'), { target: { value: 'erosion' } });
    fireEvent.click(screen.getByRole('button', { name: 'JSON' }));
    expect(screen.getByLabelText('Test input payload')).toHaveValue('{\n  "topic": "erosion"\n}');

    fireEvent.change(screen.getByLabelText('Test input payload'), {
      target: { value: '{"topic": "deltas", "seats": 2}' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Fields' }));
    expect(screen.getByLabelText('topic')).toHaveValue('deltas');
    expect(screen.getByLabelText('seats')).toHaveValue(2);
  });

  it('leaves keys the schema never mentioned alone', () => {
    // A declaration is descriptive (P12.2 TR10e): a payload may carry more
    // than it promises, and editing a declared field must not drop the rest.
    const onSave = vi.fn();
    render(
      <TestInputDialog
        value='{"topic": "erosion", "trace_id": "abc"}'
        schema={RICH}
        onClose={vi.fn()}
        onSave={onSave}
      />,
    );

    fireEvent.change(screen.getByLabelText('topic'), { target: { value: 'deltas' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(JSON.parse(onSave.mock.calls[0][0] as string)).toEqual({
      topic: 'deltas',
      trace_id: 'abc',
    });
  });

  it('clearing a control removes the key rather than sending an empty string', () => {
    const onSave = vi.fn();
    render(
      <TestInputDialog value='{"topic": "erosion"}' schema={RICH} onClose={vi.fn()} onSave={onSave} />,
    );

    fireEvent.change(screen.getByLabelText('topic'), { target: { value: '' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(onSave).toHaveBeenCalledWith('');
  });

  it('sends the reader to the JSON tab when the payload no longer parses', () => {
    render(<TestInputDialog value="" schema={RICH} onClose={vi.fn()} onSave={vi.fn()} />);

    fireEvent.click(screen.getByRole('button', { name: 'JSON' }));
    fireEvent.change(screen.getByLabelText('Test input payload'), { target: { value: '{"a":' } });
    fireEvent.click(screen.getByRole('button', { name: 'Fields' }));

    expect(screen.getByText(/Fix it on the JSON tab/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled();
  });

  it('takes an object field as JSON', () => {
    const onSave = vi.fn();
    render(<TestInputDialog value="" schema={RICH} onClose={vi.fn()} onSave={onSave} />);

    fireEvent.change(screen.getByLabelText('meta'), { target: { value: '{"source":"api"}' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(JSON.parse(onSave.mock.calls[0][0] as string)).toEqual({ meta: { source: 'api' } });
  });
});
