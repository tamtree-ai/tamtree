import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { ItemRecords, unionColumns } from './ItemRecords';

const ITEMS = [{ json: { email: 'ada@example.com', total: 3 } }, { json: { email: 'bob@x.com' } }];

describe('unionColumns', () => {
  it('takes every key any shown item carries, in first-seen order', () => {
    // The case worth seeing: item 2 is missing a field item 1 has. Reading the
    // fields off either item alone hides it.
    expect(unionColumns(ITEMS)).toEqual(['email', 'total']);
  });
});

describe('ItemRecords — read-only by default (B3 Phase 3)', () => {
  it('draws no buttons without an insert handler', () => {
    render(<ItemRecords items={ITEMS} label="What came out" />);
    // The run drawer is where you *read* a finished run. Rows that looked like
    // buttons there would promise an action with nowhere to go, and this is the
    // one property that keeps the shared renderer safe to reuse.
    expect(screen.queryByRole('button', { name: /Insert/ })).not.toBeInTheDocument();
    expect(screen.getByText('ada@example.com')).toBeInTheDocument();
  });

  it('still shows a missing field as — rather than as a blank', () => {
    render(<ItemRecords items={ITEMS} label="What came out" />);
    // "This item does not have it" and "it has it and it is empty" are
    // different answers, and the difference is usually the bug being hunted.
    expect(screen.getByTitle('Not on this item')).toBeInTheDocument();
  });
});

describe('ItemRecords — insertable when asked (B3 Phase 3)', () => {
  it('hands back the raw key and the item’s 0-based position', () => {
    const onInsertField = vi.fn();
    render(
      <ItemRecords
        items={ITEMS}
        label="What arrives"
        onInsertField={onInsertField}
        insertLabel="Insert into your code"
      />,
    );
    fireEvent.click(screen.getAllByRole('button', { name: 'Insert into your code: email' })[1]!);
    // Raw and unquoted: the caller owns the spelling, because this component
    // has no business knowing what language its text is going into.
    expect(onInsertField).toHaveBeenCalledWith('email', 1);
  });

  it('makes the whole row the target when the value fits on a line', () => {
    const onInsertField = vi.fn();
    render(
      <ItemRecords items={[{ json: { email: 'ada@example.com' } }]} label="What arrives" onInsertField={onInsertField} />,
    );
    // You are aiming at the answer, not at the label.
    const row = screen.getByRole('button', { name: 'Insert: email' });
    expect(row).toHaveTextContent('ada@example.com');
  });

  it('shrinks the target to the name when the value has its own controls', () => {
    const onInsertField = vi.fn();
    render(
      <ItemRecords
        items={[{ json: { payload: { nested: true } } }]}
        label="What arrives"
        onInsertField={onInsertField}
      />,
    );
    // A JSON block, or long text with its own Expand button. A button inside a
    // button is invalid markup that browsers resolve by dropping one of them —
    // usually the inner one, which is the one that was doing something.
    const name = screen.getByRole('button', { name: 'Insert: payload' });
    expect(name).not.toHaveTextContent('nested');
    fireEvent.click(name);
    expect(onInsertField).toHaveBeenCalledWith('payload', 0);
  });

  it('offers a field an item does not carry — it is on its sibling', () => {
    const onInsertField = vi.fn();
    render(<ItemRecords items={ITEMS} label="What arrives" onInsertField={onInsertField} />);
    // `items[1]["total"]` is a legal read that returns nothing, and the author
    // writing a loop wants exactly that field. Refusing the click here would
    // hide a field the run genuinely produced.
    fireEvent.click(screen.getAllByRole('button', { name: 'Insert: total' })[1]!);
    expect(onInsertField).toHaveBeenCalledWith('total', 1);
  });
});

/* Workbench redesign O4: the workbench's reading of a record. */
describe('ItemRecords in the workbench', () => {
  const record = {
    json: {
      Title: 'Game Theory',
      _record: { source: 'google_sheets', location: { sheet: 'Sheet1' }, hint: 2 },
    },
  };

  it('badges the location and leaves the envelope out of the rows', () => {
    render(
      <ItemRecords
        items={[record]}
        label="Output"
        variant="workbench"
        hideFields={['_record']}
        describeItem={() => ({ title: 'Record', badge: 'Sheet1 · Row 2' })}
      />,
    );
    expect(screen.getByRole('region', { name: 'Record 1' })).toBeInTheDocument();
    expect(screen.getByTestId('record-location')).toHaveTextContent('Sheet1 · Row 2');
    expect(screen.getByText('Title')).toBeInTheDocument();
    expect(screen.queryByText('_record')).toBeNull();
  });

  it('keeps the micro-label strip everywhere else', () => {
    render(<ItemRecords items={[record]} label="Output" />);
    expect(screen.getByText('Item 1').className).toContain('uppercase');
    expect(screen.getByText('_record')).toBeInTheDocument();
  });
});
