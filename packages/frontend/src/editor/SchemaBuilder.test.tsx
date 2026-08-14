import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { SchemaBuilder } from './SchemaBuilder';

function setup(value: unknown = null) {
  const onChange = vi.fn();
  const utils = render(
    <SchemaBuilder label="Fields this trigger sends" value={value} onChange={onChange} />,
  );
  return { ...utils, onChange };
}

const CUSTOMER = {
  type: 'object',
  properties: { email: { type: 'string', examples: ['ada@example.com'] } },
  required: ['email'],
};

describe('SchemaBuilder (T3.4)', () => {
  it('renders a saved schema as typed rows, not JSON', () => {
    setup(CUSTOMER);
    expect(screen.getByLabelText('Field name email')).toHaveValue('email');
    expect(screen.getByLabelText('Type of email')).toHaveValue('string');
    expect(screen.getByLabelText('Example for email')).toHaveValue('ada@example.com');
    expect(screen.getByLabelText('email is always sent')).toBeChecked();
  });

  it('saves a schema built from rows', () => {
    const { onChange } = setup(null);
    fireEvent.click(screen.getByRole('button', { name: '+ Add field' }));
    fireEvent.change(screen.getByLabelText(/^Field name/), { target: { value: 'topic' } });

    expect(onChange).toHaveBeenLastCalledWith({
      type: 'object',
      properties: { topic: { type: 'string' } },
    });
  });

  it('carries the type, the example and the required tick into the schema', () => {
    const { onChange } = setup(null);
    fireEvent.click(screen.getByRole('button', { name: '+ Add field' }));
    fireEvent.change(screen.getByLabelText(/^Field name/), { target: { value: 'seats' } });
    fireEvent.change(screen.getByLabelText('Type of seats'), { target: { value: 'integer' } });
    fireEvent.change(screen.getByLabelText('Example for seats'), { target: { value: '3' } });
    fireEvent.click(screen.getByLabelText('seats is always sent'));

    expect(onChange).toHaveBeenLastCalledWith({
      type: 'object',
      properties: { seats: { type: 'integer', examples: [3] } },
      required: ['seats'],
    });
  });

  it('clears the param when the last field goes', () => {
    const { onChange } = setup(CUSTOMER);
    fireEvent.click(screen.getByRole('button', { name: 'Remove email' }));
    expect(onChange).toHaveBeenLastCalledWith(undefined);
  });

  it('keeps the JSON view as a synced escape hatch', () => {
    const { onChange } = setup(CUSTOMER);

    fireEvent.click(screen.getByRole('button', { name: 'JSON' }));
    const box = screen.getByLabelText('Schema as JSON');
    expect(box).toHaveValue(JSON.stringify(CUSTOMER, null, 2));

    fireEvent.change(box, {
      target: { value: '{"type":"object","properties":{"ticket":{"type":"string"}}}' },
    });
    expect(onChange).toHaveBeenLastCalledWith({
      type: 'object',
      properties: { ticket: { type: 'string' } },
    });
  });

  it('nests an object field', () => {
    const { onChange } = setup({ type: 'object', properties: { customer: { type: 'object' } } });

    fireEvent.click(screen.getByRole('button', { name: '+ Add nested field' }));
    fireEvent.change(screen.getByLabelText(/^Field name customer ›/), {
      target: { value: 'name' },
    });

    expect(onChange).toHaveBeenLastCalledWith({
      type: 'object',
      properties: { customer: { type: 'object', properties: { name: { type: 'string' } } } },
    });
  });

  it('describes the fields of each item of an array', () => {
    const { onChange } = setup({ type: 'object', properties: { lines: { type: 'array' } } });
    fireEvent.click(screen.getByRole('button', { name: '+ Add field to each item' }));
    fireEvent.change(screen.getByLabelText(/^Field name lines ›/), { target: { value: 'sku' } });

    expect(onChange).toHaveBeenLastCalledWith({
      type: 'object',
      properties: {
        lines: { type: 'array', items: { type: 'object', properties: { sku: { type: 'string' } } } },
      },
    });
  });

  it('names a duplicate rather than saving two fields under one key', () => {
    setup(CUSTOMER);
    fireEvent.click(screen.getByRole('button', { name: '+ Add field' }));
    fireEvent.change(screen.getAllByLabelText(/^Field name/)[1], { target: { value: 'email' } });
    // Both rows are flagged — the clash is between them, not on one of them.
    expect(screen.getAllByText('Two fields can’t share a name.')).toHaveLength(2);
  });
});

describe('generate from sample (T3.5)', () => {
  // Zero rows: the paste box is the empty state itself (T3.19), no toggle to
  // click first.
  function paste(text: string) {
    fireEvent.change(screen.getByLabelText('Sample payload'), { target: { value: text } });
  }

  it('turns a pasted payload into reviewable rows', () => {
    const { onChange } = setup(null);
    paste('{"email": "ada@example.com", "nickname": null, "seats": 3}');
    fireEvent.click(screen.getByRole('button', { name: 'Use these fields' }));

    // The null survives as an untyped field, and nothing is marked required.
    expect(onChange).toHaveBeenLastCalledWith({
      type: 'object',
      properties: {
        email: { type: 'string', examples: ['ada@example.com'] },
        nickname: {},
        seats: { type: 'integer', examples: [3] },
      },
    });
    expect(screen.getByLabelText('email is always sent')).not.toBeChecked();
  });

  it('will not import something that is not a payload', () => {
    setup(null);
    paste('"just a string"');
    expect(screen.getByRole('button', { name: 'Use these fields' })).toBeDisabled();
    expect(screen.getByText(/Paste one JSON object/)).toBeInTheDocument();
  });

  it('says so while the sample is half-pasted rather than silently refusing', () => {
    setup(null);
    paste('{"email":');
    expect(screen.getByText('This isn’t valid JSON yet.')).toBeInTheDocument();
  });

  it('takes the first element of a pasted list of items', () => {
    const { onChange } = setup(null);
    paste('[{"id": 1}, {"id": 2}]');
    fireEvent.click(screen.getByRole('button', { name: 'Use these fields' }));
    expect(onChange).toHaveBeenLastCalledWith({
      type: 'object',
      properties: { id: { type: 'integer', examples: [1] } },
    });
  });
});

describe('sample import review (T3.19 — fixes D1)', () => {
  // D1: Generate-from-sample used to call `commit(generated)` straight away,
  // silently replacing every row already on the schema. With existing rows in
  // place, a parsed sample now stops at a review step instead.
  function pasteOverExisting(text: string) {
    fireEvent.click(screen.getByRole('button', { name: 'Generate from sample' }));
    fireEvent.change(screen.getByLabelText('Sample payload'), { target: { value: text } });
    fireEvent.click(screen.getByRole('button', { name: 'Use these fields' }));
  }

  it('does not touch existing rows until Replace or Merge is chosen', () => {
    const { onChange } = setup(CUSTOMER);
    pasteOverExisting('{"email": "new@example.com", "seats": 3}');

    expect(onChange).not.toHaveBeenCalled();
    expect(screen.getByLabelText('Field name email')).toHaveValue('email');
    expect(screen.getByRole('button', { name: 'Replace all 1' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Add the 1 new one' })).toBeInTheDocument();
  });

  it('Replace swaps every row for the sample', () => {
    const { onChange } = setup(CUSTOMER);
    pasteOverExisting('{"ticket": "T-1"}');
    fireEvent.click(screen.getByRole('button', { name: 'Replace all 1' }));

    expect(onChange).toHaveBeenLastCalledWith({
      type: 'object',
      properties: { ticket: { type: 'string', examples: ['T-1'] } },
    });
    expect(screen.queryByLabelText('Field name email')).not.toBeInTheDocument();
  });

  it('Merge keeps the existing row exactly and appends only the new one', () => {
    const { onChange } = setup(CUSTOMER);
    pasteOverExisting('{"email": "ignored@example.com", "seats": 3}');
    fireEvent.click(screen.getByRole('button', { name: 'Add the 1 new one' }));

    expect(onChange).toHaveBeenLastCalledWith({
      type: 'object',
      properties: {
        email: { type: 'string', examples: ['ada@example.com'] },
        seats: { type: 'integer', examples: [3] },
      },
      required: ['email'],
    });
  });

  it('disables Merge when the sample has nothing new to add', () => {
    setup(CUSTOMER);
    pasteOverExisting('{"email": "ignored@example.com"}');
    expect(screen.getByRole('button', { name: 'No new fields to add' })).toBeDisabled();
  });
});

describe('external edits', () => {
  it('resyncs when the value changes underneath the panel', () => {
    const { rerender } = setup(CUSTOMER);
    rerender(
      <SchemaBuilder
        label="Fields this trigger sends"
        value={{ type: 'object', properties: { ticket: { type: 'string' } } }}
        onChange={vi.fn()}
      />,
    );
    expect(screen.getByLabelText('Field name ticket')).toBeInTheDocument();
    expect(screen.queryByLabelText('Field name email')).not.toBeInTheDocument();
  });

  it('counts nested fields too, so a long schema is legible at a glance', () => {
    setup({
      type: 'object',
      properties: {
        a: { type: 'string' },
        b: { type: 'object', properties: { c: { type: 'string' } } },
      },
    });
    expect(screen.getByText('3 fields')).toBeInTheDocument();
  });
});
