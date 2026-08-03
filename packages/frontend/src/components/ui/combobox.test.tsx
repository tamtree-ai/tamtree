import { fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';
import { describe, expect, it, vi } from 'vitest';

import { Combobox } from './combobox';

const OPTIONS = [
  { value: 'country', hint: 'LK · AU' },
  { value: 'page' },
  { value: 'tags' },
];

function Harness({ allowCustom = true, onChange = vi.fn() }) {
  const [value, setValue] = useState('');
  return (
    <Combobox
      aria-label="Field"
      value={value}
      options={OPTIONS}
      allowCustom={allowCustom}
      onChange={(next) => {
        setValue(next);
        onChange(next);
      }}
    />
  );
}

const open = () => fireEvent.click(screen.getByLabelText('Field'));

describe('Combobox', () => {
  it('filters the options by what is typed', () => {
    render(<Harness />);
    open();
    fireEvent.change(screen.getByLabelText('Search'), { target: { value: 'ag' } });
    expect(screen.getByRole('option', { name: /tags/ })).toBeTruthy();
    expect(screen.queryByRole('option', { name: /country/ })).toBeNull();
  });

  it('shows a field’s sample values as a hint', () => {
    render(<Harness />);
    open();
    expect(screen.getByText('LK · AU')).toBeTruthy();
  });

  it('chooses an option and closes', () => {
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    open();
    fireEvent.click(screen.getByRole('option', { name: /country/ }));
    expect(onChange).toHaveBeenCalledWith('country');
    expect(screen.queryByLabelText('Search')).toBeNull();
  });

  it('keeps a typed value that matches no option', () => {
    // The suggestion list is read from what chunks happen to carry, so it is
    // helpful and incomplete: a key exists the moment a document is re-ingested
    // with it, before this list has ever seen it.
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    open();
    fireEvent.change(screen.getByLabelText('Search'), { target: { value: 'region' } });
    fireEvent.click(screen.getByText(/Use “region”/));
    expect(onChange).toHaveBeenCalledWith('region');
  });

  it('refuses an unknown value when the list is a vocabulary', () => {
    render(<Harness allowCustom={false} />);
    open();
    fireEvent.change(screen.getByLabelText('Search'), { target: { value: 'region' } });
    expect(screen.queryByText(/Use “region”/)).toBeNull();
    expect(screen.getByText('Nothing matches.')).toBeTruthy();
  });

  it('takes the first match on Enter', () => {
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    open();
    const search = screen.getByLabelText('Search');
    fireEvent.change(search, { target: { value: 'pa' } });
    fireEvent.keyDown(search, { key: 'Enter' });
    expect(onChange).toHaveBeenCalledWith('page');
  });
});
