import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

import { TriggerDataTable } from './TriggerDataTable';

const SCHEMA = {
  type: 'object',
  properties: { topic: { type: 'string' }, description: { type: 'string' } },
};
const CASE = { kind: 'case' as const, caseName: 'Gravity fact', editHref: '/evals/s1?case=c1' };

function table(props: Partial<Parameters<typeof TriggerDataTable>[0]> = {}) {
  return render(
    <MemoryRouter>
      <TriggerDataTable items={[]} origin={{ kind: 'none' }} schema={SCHEMA} {...props} />
    </MemoryRouter>,
  );
}

describe('TriggerDataTable (manual-trigger-panel)', () => {
  it('shows a case it can’t edit read-only, and where to edit it', () => {
    table({
      items: [{ json: { topic: 'gravity', description: 'time runs slower' } }],
      origin: { ...CASE, shared: true },
    });
    expect(screen.getByText('Test case: Gravity fact · read-only')).toBeInTheDocument();
    expect(screen.getByText('gravity')).toBeInTheDocument();
    // The values are shown locked, never as inputs.
    for (const box of screen.getAllByRole('textbox')) expect(box).toHaveAttribute('aria-readonly', 'true');
    expect(screen.getByTestId('trigger-data-locked')).toHaveTextContent(/belongs to another flow’s tests/);
    expect(screen.getByRole('link', { name: 'Open in Evals' })).toHaveAttribute(
      'href',
      '/evals/s1?case=c1',
    );
  });

  it('says above the table that a past run’s values are locked, and offers the way out', () => {
    const onEditCopy = vi.fn();
    const onUseOwnValues = vi.fn();
    table({
      items: [{ json: { topic: 'group chats' } }],
      origin: { kind: 'run', runId: 'run-0000b8e1fe' },
      onEditCopy,
      onUseOwnValues,
    });
    expect(screen.getByText('Run #b8e1fe · read-only')).toBeInTheDocument();
    const notice = screen.getByTestId('trigger-data-locked');
    expect(notice).toHaveTextContent('These are the values run #b8e1fe started with. A past run can’t be changed.');
    // Said before the table, not after it.
    expect(notice.compareDocumentPosition(screen.getByText('group chats')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByRole('textbox', { name: 'topic (read-only)' })).toHaveAttribute('aria-readonly', 'true');
    fireEvent.click(screen.getByRole('button', { name: 'Edit a copy as a test case' }));
    expect(onEditCopy).toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Use your own values' }));
    expect(onUseOwnValues).toHaveBeenCalled();
  });

  it('edits a case from this flow’s tests in place, and says where it saves', () => {
    const onChange = vi.fn();
    table({ items: [{ json: { topic: 'gravity' } }], origin: CASE, onChange });
    expect(screen.getByText('Changes save to this test case.')).toBeInTheDocument();
    const topic = screen.getByRole('textbox', { name: 'topic' });
    fireEvent.change(topic, { target: { value: 'tides' } });
    fireEvent.blur(topic);
    expect(onChange).toHaveBeenCalledWith([{ json: { topic: 'tides' } }]);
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

  it('clears the values when the last one is emptied', () => {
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

  it('shows every field in the JSON view, with null where it has no value', () => {
    table({ items: [{ json: { topic: 'x' } }], onChange: vi.fn() });
    fireEvent.click(screen.getByRole('button', { name: 'JSON' }));
    expect(JSON.parse((screen.getByLabelText('Data as JSON') as HTMLTextAreaElement).value)).toEqual({
      topic: 'x',
      description: null,
    });
  });

  it('commits the JSON view on blur, and describes the keys it adds', () => {
    const onChange = vi.fn();
    const onSchemaChange = vi.fn();
    table({
      items: [{ json: { topic: 'x' } }],
      schemaField: { label: 'Fields', value: SCHEMA },
      onChange,
      onSchemaChange,
    });
    fireEvent.click(screen.getByRole('button', { name: 'JSON' }));
    fireEvent.change(screen.getByLabelText('Data as JSON'), {
      target: { value: '{"topic": "x", "description": null, "seats": 3}' },
    });
    fireEvent.blur(screen.getByLabelText('Data as JSON'));
    expect(onChange).toHaveBeenCalledWith([{ json: { topic: 'x', seats: 3 } }]);
    const schema = onSchemaChange.mock.calls[0]?.[0] as { properties: Record<string, unknown> };
    expect(Object.keys(schema.properties)).toEqual(['topic', 'description', 'seats']);
  });

  it('does not touch the fields when the JSON adds no key', () => {
    const onSchemaChange = vi.fn();
    table({ items: [{ json: { topic: 'x' } }], onChange: vi.fn(), onSchemaChange });
    fireEvent.click(screen.getByRole('button', { name: 'JSON' }));
    fireEvent.change(screen.getByLabelText('Data as JSON'), { target: { value: '{"topic": "y"}' } });
    fireEvent.blur(screen.getByLabelText('Data as JSON'));
    expect(onSchemaChange).not.toHaveBeenCalled();
  });

  it('shows the JSON read-only when it can’t be edited', () => {
    table({ items: [{ json: { topic: 'x' } }], origin: { kind: 'run', runId: 'run-123456' } });
    fireEvent.click(screen.getByRole('button', { name: 'JSON' }));
    expect(screen.getByLabelText('Data as JSON')).toHaveAttribute('readonly');
  });

  it('keeps half-typed JSON in the box and saves nothing', () => {
    const onChange = vi.fn();
    table({ items: [{ json: { topic: 'x' } }], onChange });
    fireEvent.click(screen.getByRole('button', { name: 'JSON' }));
    fireEvent.change(screen.getByLabelText('Data as JSON'), { target: { value: '{"topic": ' } });
    fireEvent.blur(screen.getByLabelText('Data as JSON'));
    expect(onChange).not.toHaveBeenCalled();
    expect(screen.getByText(/It isn’t saved yet/)).toBeInTheDocument();
  });

  it('offers Save as test case once there are typed values', () => {
    const onSaveAsCase = vi.fn();
    table({ items: [{ json: { topic: 'x' } }], onChange: vi.fn(), onSaveAsCase });
    fireEvent.click(screen.getByRole('button', { name: 'Save as test case' }));
    expect(onSaveAsCase).toHaveBeenCalled();
  });

  it('with no fields, says so and offers + Add field — no paste box', () => {
    table({
      schema: undefined,
      schemaField: { label: 'Fields', value: null },
      onChange: vi.fn(),
      onSchemaChange: vi.fn(),
    });
    expect(screen.getByText('No fields yet — add one to send it to later steps.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '+ Add field' })).toBeInTheDocument();
    expect(screen.queryByLabelText('Sample payload')).not.toBeInTheDocument();
  });

  it('adds a field as a row in the table, with its value, on Enter', () => {
    const onChange = vi.fn();
    const onSchemaChange = vi.fn();
    table({ schemaField: { label: 'Fields', value: SCHEMA }, onChange, onSchemaChange });
    fireEvent.click(screen.getByRole('button', { name: '+ Add field' }));
    fireEvent.change(screen.getByLabelText('New field name'), { target: { value: 'seats' } });
    fireEvent.change(screen.getByLabelText('New field value'), { target: { value: 'three' } });
    fireEvent.keyDown(screen.getByLabelText('New field value'), { key: 'Enter' });
    const schema = onSchemaChange.mock.calls[0]?.[0] as { properties: Record<string, unknown> };
    expect(Object.keys(schema.properties)).toEqual(['topic', 'description', 'seats']);
    expect(onChange).toHaveBeenCalledWith([{ json: { seats: 'three' } }]);
  });

  it('renames a field in place and carries its value', () => {
    const onChange = vi.fn();
    const onSchemaChange = vi.fn();
    table({
      items: [{ json: { topic: 'x' } }],
      schemaField: { label: 'Fields', value: SCHEMA },
      onChange,
      onSchemaChange,
    });
    const name = screen.getByLabelText('Name of topic');
    fireEvent.change(name, { target: { value: 'subject' } });
    fireEvent.blur(name);
    const schema = onSchemaChange.mock.calls[0]?.[0] as { properties: Record<string, unknown> };
    expect(Object.keys(schema.properties)).toEqual(['subject', 'description']);
    expect(onChange).toHaveBeenCalledWith([{ json: { subject: 'x' } }]);
  });

  it('changes a field’s type from the button at the end of its value box', async () => {
    const onSchemaChange = vi.fn();
    table({ schemaField: { label: 'Fields', value: SCHEMA }, onChange: vi.fn(), onSchemaChange });
    fireEvent.pointerDown(screen.getByRole('button', { name: 'Type of topic' }), {
      button: 0,
      pointerType: 'mouse',
    });
    fireEvent.click(await screen.findByRole('menuitem', { name: /Number/ }));
    const schema = onSchemaChange.mock.calls[0]?.[0] as {
      properties: Record<string, { type: string }>;
    };
    expect(schema.properties.topic?.type).toBe('number');
  });

  it('expands a value box to edit more, and collapses it again', () => {
    table({ items: [{ json: { topic: 'x' } }], onChange: vi.fn() });
    const topic = screen.getByRole('textbox', { name: 'topic' });
    expect(topic).toHaveAttribute('rows', '1');
    fireEvent.click(screen.getAllByRole('button', { name: 'Expand to edit more' })[0]!);
    expect(topic).toHaveAttribute('rows', '6');
    fireEvent.click(screen.getByRole('button', { name: 'Collapse to one line' }));
    expect(topic).toHaveAttribute('rows', '1');
  });

  it('shows the count and the shared Fields | JSON switch in the header', () => {
    table({ onChange: vi.fn() });
    expect(screen.getByText('2')).toBeInTheDocument();
    expect(screen.getByRole('group', { name: 'Data view' })).toBeInTheDocument();
  });

  it('refuses a new field whose name is taken', () => {
    const onSchemaChange = vi.fn();
    table({ schemaField: { label: 'Fields', value: SCHEMA }, onChange: vi.fn(), onSchemaChange });
    fireEvent.click(screen.getByRole('button', { name: '+ Add field' }));
    fireEvent.change(screen.getByLabelText('New field name'), { target: { value: 'topic' } });
    expect(screen.getByText('Another field has that name.')).toBeInTheDocument();
    fireEvent.keyDown(screen.getByLabelText('New field name'), { key: 'Enter' });
    expect(onSchemaChange).not.toHaveBeenCalled();
  });

  it('keeps editing the fields even when the values are read-only', () => {
    table({
      items: [{ json: { topic: 'x' } }],
      origin: { kind: 'run', runId: 'run-123456' },
      schemaField: { label: 'Fields', value: SCHEMA },
      onSchemaChange: vi.fn(),
    });
    expect(screen.queryByRole('textbox', { name: 'topic' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: '+ Add field' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'More actions for topic' })).toBeInTheDocument();
  });
});
