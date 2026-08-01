import { fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';
import { describe, expect, it, vi } from 'vitest';

import { TagInput } from './tag-input';

function Harness({ initial = [] as string[], onChange = vi.fn() }) {
  const [tags, setTags] = useState(initial);
  return (
    <TagInput
      value={tags}
      onChange={(next) => {
        setTags(next);
        onChange(next);
      }}
    />
  );
}

describe('TagInput', () => {
  it('commits on Enter, not per keystroke', () => {
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    const input = screen.getByLabelText('Tags');

    fireEvent.change(input, { target: { value: 'bil' } });
    fireEvent.change(input, { target: { value: 'billing' } });
    expect(onChange).not.toHaveBeenCalled();

    fireEvent.keyDown(input, { key: 'Enter' });
    expect(onChange).toHaveBeenCalledWith(['billing']);
    expect(screen.getByText('billing')).toBeTruthy();
  });

  it('splits a pasted list on commas', () => {
    // Where most of these come from is a spreadsheet column.
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    fireEvent.change(screen.getByLabelText('Tags'), { target: { value: 'hr, billing , hr' } });
    fireEvent.blur(screen.getByLabelText('Tags'));
    expect(onChange).toHaveBeenCalledWith(['hr', 'billing']);
  });

  it('does not report a change when nothing new was added', () => {
    const onChange = vi.fn();
    render(<Harness initial={['hr']} onChange={onChange} />);
    fireEvent.change(screen.getByLabelText('Tags'), { target: { value: ' hr , ' } });
    fireEvent.blur(screen.getByLabelText('Tags'));
    expect(onChange).not.toHaveBeenCalled();
  });

  it('removes a chip by its button and by Backspace on an empty draft', () => {
    const onChange = vi.fn();
    render(<Harness initial={['hr', 'billing']} onChange={onChange} />);
    fireEvent.click(screen.getByLabelText('Remove hr'));
    expect(onChange).toHaveBeenLastCalledWith(['billing']);

    fireEvent.keyDown(screen.getByLabelText('Tags'), { key: 'Backspace' });
    expect(onChange).toHaveBeenLastCalledWith([]);
  });

  it('does not submit the surrounding form when Enter adds a tag', () => {
    // Adding a tag is not the same gesture as saving the thing it is on.
    const onSubmit = vi.fn((event: React.FormEvent) => event.preventDefault());
    render(
      <form onSubmit={onSubmit}>
        <Harness />
      </form>,
    );
    fireEvent.change(screen.getByLabelText('Tags'), { target: { value: 'hr' } });
    fireEvent.keyDown(screen.getByLabelText('Tags'), { key: 'Enter' });
    expect(onSubmit).not.toHaveBeenCalled();
  });
});
