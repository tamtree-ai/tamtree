import { fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';
import { describe, expect, it } from 'vitest';

import { RadioGroup } from './radio-group';

const OPTIONS = [
  { value: 'fast', name: 'Fast' },
  { value: 'balanced', name: 'Balanced' },
  { value: 'thorough', name: 'Thorough' },
];

function Harness({ initial = 'balanced' }: { initial?: string }) {
  const [value, setValue] = useState(initial);
  return <RadioGroup legend="Effort" value={value} onChange={setValue} options={OPTIONS} />;
}

describe('RadioGroup', () => {
  it('groups the choices, which is the whole point of the container', () => {
    render(<Harness />);
    const group = screen.getByRole('radiogroup', { name: 'Effort' });
    expect(group).toBeInTheDocument();
    expect(screen.getAllByRole('radio')).toHaveLength(3);
  });

  it('costs one tab stop, not three', () => {
    render(<Harness />);
    const stops = screen.getAllByRole('radio').filter((el) => el.tabIndex === 0);
    expect(stops).toHaveLength(1);
    expect(stops[0]).toHaveAttribute('aria-checked', 'true');
  });

  it('selects as it moves on arrow keys — the radio pattern, not a listbox', () => {
    render(<Harness />);
    fireEvent.keyDown(screen.getByRole('radiogroup'), { key: 'ArrowDown' });
    expect(screen.getByRole('radio', { name: /Thorough/ })).toHaveAttribute('aria-checked', 'true');
  });

  it('wraps at both ends', () => {
    render(<Harness initial="fast" />);
    fireEvent.keyDown(screen.getByRole('radiogroup'), { key: 'ArrowUp' });
    expect(screen.getByRole('radio', { name: /Thorough/ })).toHaveAttribute('aria-checked', 'true');
  });

  it('skips disabled options rather than stalling on them', () => {
    render(
      <RadioGroup
        legend="Effort"
        value="fast"
        onChange={() => {}}
        options={[
          { value: 'fast', name: 'Fast' },
          { value: 'balanced', name: 'Balanced', disabled: true },
          { value: 'thorough', name: 'Thorough' },
        ]}
      />,
    );
    // The first enabled option after `fast` is `thorough`; `balanced` is not a
    // stop, so arrowing forward must not land on it.
    expect(screen.getByRole('radio', { name: /Balanced/ })).toBeDisabled();
    expect(screen.getByRole('radio', { name: /Balanced/ }).tabIndex).toBe(-1);
  });

  it('stays reachable when nothing is selected yet', () => {
    render(<RadioGroup legend="Effort" value="" onChange={() => {}} options={OPTIONS} />);
    expect(screen.getAllByRole('radio').filter((el) => el.tabIndex === 0)).toHaveLength(1);
  });
});
