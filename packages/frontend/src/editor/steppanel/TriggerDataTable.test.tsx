import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

import { TriggerDataTable } from './TriggerDataTable';

const SCHEMA = {
  type: 'object',
  properties: { topic: { type: 'string' }, description: { type: 'string' } },
};

function table(props: Partial<Parameters<typeof TriggerDataTable>[0]> = {}) {
  return render(
    <MemoryRouter>
      <TriggerDataTable items={[]} origin={{ kind: 'none' }} schema={SCHEMA} {...props} />
    </MemoryRouter>,
  );
}

describe('TriggerDataTable (manual-trigger-panel)', () => {
  it('shows a picked case’s values read-only, and where to edit them', () => {
    table({
      items: [{ json: { topic: 'gravity', description: 'time runs slower' } }],
      origin: { kind: 'case', caseName: 'Gravity fact', editHref: '/evals/s1?case=c1' },
      onChange: vi.fn(),
    });
    expect(screen.getByText('Test case: Gravity fact')).toBeInTheDocument();
    expect(screen.getByText('gravity')).toBeInTheDocument();
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Edit in Evals' })).toHaveAttribute(
      'href',
      '/evals/s1?case=c1',
    );
  });

  it('with no case picked, offers an input per declared field and commits on blur', () => {
    const onChange = vi.fn();
    table({ onChange });
    expect(screen.getByText('Your values')).toBeInTheDocument();
    const topic = screen.getByRole('textbox', { name: 'topic' });
    fireEvent.change(topic, { target: { value: 'group chats' } });
    expect(onChange).not.toHaveBeenCalled();
    fireEvent.blur(topic);
    expect(onChange).toHaveBeenCalledWith([{ json: { topic: 'group chats' } }]);
  });

  it('clears the typed values when the last one is emptied', () => {
    const onChange = vi.fn();
    table({ items: [{ json: { topic: 'x' } }], onChange });
    const topic = screen.getByRole('textbox', { name: 'topic' });
    fireEvent.change(topic, { target: { value: '' } });
    fireEvent.blur(topic);
    expect(onChange).toHaveBeenCalledWith(null);
  });

  it('keeps a key the declaration never mentions as its own row', () => {
    table({ items: [{ json: { extra: 'kept' } }], onChange: vi.fn() });
    expect(screen.getByRole('textbox', { name: 'extra' })).toHaveValue('kept');
  });

  it('offers Save as test case once there are typed values', () => {
    const onSaveAsCase = vi.fn();
    table({ items: [{ json: { topic: 'x' } }], onChange: vi.fn(), onSaveAsCase });
    fireEvent.click(screen.getByRole('button', { name: 'Save as test case' }));
    expect(onSaveAsCase).toHaveBeenCalled();
  });

  it('asks for fields when the trigger describes none', () => {
    table({
      schema: undefined,
      schemaField: { label: 'Fields', value: null },
      onChange: vi.fn(),
    });
    expect(
      screen.getByText('Add the fields this trigger sends, then type a value for each.'),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Add fields' })).toBeInTheDocument();
  });
});
