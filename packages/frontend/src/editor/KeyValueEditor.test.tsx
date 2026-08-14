import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { KeyValueEditor } from './KeyValueEditor';
import type { KvShape } from './key-value-rows';

function setup(
  value: unknown = null,
  { shape = 'map' as KvShape, noun = 'field' } = {},
) {
  const onChange = vi.fn();
  const utils = render(
    <KeyValueEditor
      label="Fields"
      shape={shape}
      noun={noun}
      value={value}
      onChange={onChange}
      upstreamNames={['Fetch orders']}
      upstreamSteps={[{ id: 'fetch', name: 'Fetch orders' }]}
    />,
  );
  return { ...utils, onChange };
}

/** Radix menus open on pointerdown in this environment, not click. */
function openRowMenu(index: number) {
  fireEvent.pointerDown(
    screen.getByRole('button', { name: `More actions for field ${index}` }),
    { button: 0, pointerType: 'mouse' },
  );
}

describe('KeyValueEditor rows (T3.13)', () => {
  it('renders a saved map as named rows rather than a JSON blob', () => {
    setup({ email: 'ada@example.com', status: 'new' });
    expect(screen.getByLabelText('Field name 1')).toHaveValue('email');
    expect(screen.getByLabelText('Field name 2')).toHaveValue('status');
    expect(screen.queryByLabelText('Fields as JSON')).not.toBeInTheDocument();
  });

  it('gives every row the Insert data menu a string param gets — the whole point', () => {
    setup({ email: '' });
    expect(screen.getByRole('button', { name: /insert data/i })).toBeInTheDocument();
  });

  it('adds a row and writes the name into the param value', () => {
    const { onChange } = setup({});
    fireEvent.click(screen.getByRole('button', { name: /add field/i }));
    fireEvent.change(screen.getByLabelText('Field name 1'), { target: { value: 'email' } });
    expect(onChange).toHaveBeenLastCalledWith({ email: '' });
  });

  it('edits a value through the pill control', () => {
    const { onChange } = setup({ email: '' });
    const box = screen.getByRole('textbox', { name: 'Field value 1' });
    box.textContent = 'ada@example.com';
    fireEvent.input(box);
    expect(onChange).toHaveBeenLastCalledWith({ email: 'ada@example.com' });
  });

  it('removes a row from its ⋯ menu', () => {
    const { onChange } = setup({ email: 'a', status: 'new' });
    openRowMenu(1);
    fireEvent.click(screen.getByRole('menuitem', { name: 'Remove' }));
    expect(onChange).toHaveBeenLastCalledWith({ status: 'new' });
  });

  it('reorders rows from the ⋯ menu — a map’s order is what the author reads back', () => {
    const { onChange } = setup({ email: 'a', status: 'new' });
    openRowMenu(2);
    fireEvent.click(screen.getByRole('menuitem', { name: 'Move up' }));
    expect(Object.keys(onChange.mock.lastCall![0] as object)).toEqual(['status', 'email']);
  });

  it('says when two rows share a name instead of silently keeping the last', () => {
    setup({ email: 'a' });
    fireEvent.click(screen.getByRole('button', { name: /add field/i }));
    fireEvent.change(screen.getByLabelText('Field name 2'), { target: { value: 'email' } });
    expect(screen.getAllByText(/share a name/i).length).toBeGreaterThan(0);
  });

  it('renders a structured value as JSON text on that row alone', () => {
    setup({ total: { field: 'amount', op: 'sum' } });
    const box = screen.getByLabelText('Field value 1') as HTMLTextAreaElement;
    expect(box.tagName).toBe('TEXTAREA');
    expect(JSON.parse(box.value)).toEqual({ field: 'amount', op: 'sum' });
  });

  it('keeps the Code node’s input_data as a list of {key, value}', () => {
    const { onChange } = setup([{ key: 'who', value: 'ada' }], { shape: 'rows', noun: 'input' });
    expect(screen.getByLabelText('Input name 1')).toHaveValue('who');
    fireEvent.change(screen.getByLabelText('Input name 1'), { target: { value: 'name' } });
    expect(onChange).toHaveBeenLastCalledWith([{ key: 'name', value: 'ada' }]);
  });

  it('shows the empty hint, not an empty box', () => {
    render(
      <KeyValueEditor
        label="Fields"
        shape="map"
        value={{}}
        onChange={vi.fn()}
        upstreamNames={[]}
        emptyHint="No fields yet — add one to set a value on every item."
      />,
    );
    expect(screen.getByText(/add one to set a value on every item/i)).toBeInTheDocument();
  });
});

describe('KeyValueEditor JSON view', () => {
  it('edits the same document as the rows, both ways', () => {
    const { onChange } = setup({ email: 'a' });
    fireEvent.click(screen.getByRole('button', { name: 'JSON' }));
    const box = screen.getByLabelText('Fields as JSON') as HTMLTextAreaElement;
    expect(JSON.parse(box.value)).toEqual({ email: 'a' });

    fireEvent.change(box, { target: { value: '{"email": "a", "status": "new"}' } });
    expect(onChange).toHaveBeenLastCalledWith({ email: 'a', status: 'new' });

    fireEvent.click(screen.getByRole('button', { name: 'Fields' }));
    expect(screen.getByLabelText('Field name 2')).toHaveValue('status');
  });

  it('holds the last valid value while the text is mid-edit', () => {
    const { onChange } = setup({ email: 'a' });
    fireEvent.click(screen.getByRole('button', { name: 'JSON' }));
    const box = screen.getByLabelText('Fields as JSON');
    fireEvent.change(box, { target: { value: '{"email": ' } });
    expect(screen.getByText(/not valid json yet/i)).toBeInTheDocument();
    expect(onChange).not.toHaveBeenCalled();
  });
});

describe('KeyValueEditor with a value rows cannot hold', () => {
  it('shows the raw JSON and says why, rather than dropping the expression', () => {
    setup('{{ $json["everything"] }}');
    expect(screen.queryByLabelText('Field name 1')).not.toBeInTheDocument();
    expect(screen.getByLabelText('Fields as JSON')).toHaveValue('{{ $json["everything"] }}');
    expect(screen.getByText(/set as a whole/i)).toBeInTheDocument();
  });
});
