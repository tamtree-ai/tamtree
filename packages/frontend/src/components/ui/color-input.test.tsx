import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { ColorInput, isHexColor } from './color-input';

const FALLBACK = '#1f6f43';

describe('isHexColor', () => {
  it('accepts a full six-digit hex and nothing shorter', () => {
    expect(isHexColor('#1f6f43')).toBe(true);
    expect(isHexColor('  #1F6F43  ')).toBe(true);
    expect(isHexColor('#1f6')).toBe(false);
    expect(isHexColor('rebeccapurple')).toBe(false);
    expect(isHexColor('')).toBe(false);
  });
});

describe('ColorInput', () => {
  it('writes the same value from either half', () => {
    const onChange = vi.fn();
    render(<ColorInput id="c" value="#123456" fallback={FALLBACK} onChange={onChange} />);

    fireEvent.change(screen.getByLabelText('Colour swatch'), { target: { value: '#abcdef' } });
    expect(onChange).toHaveBeenCalledWith('#abcdef');

    fireEvent.change(screen.getByRole('textbox'), { target: { value: '#fedcba' } });
    expect(onChange).toHaveBeenCalledWith('#fedcba');
  });

  /* The reason `fallback` exists: the native picker coerces anything it cannot
     parse to #000000, so a hex being typed would flash black on every keystroke
     between `#` and the sixth digit. */
  it('holds the swatch on the fallback while the text is not yet a colour', () => {
    const { rerender } = render(
      <ColorInput id="c" value="#1f6" fallback={FALLBACK} onChange={() => {}} />,
    );
    expect(screen.getByLabelText('Colour swatch')).toHaveValue(FALLBACK);

    rerender(<ColorInput id="c" value="#abcdef" fallback={FALLBACK} onChange={() => {}} />);
    expect(screen.getByLabelText('Colour swatch')).toHaveValue('#abcdef');
  });

  it('puts the id on the text half, so a Field label points at something typeable', () => {
    render(<ColorInput id="accent" value="" fallback={FALLBACK} onChange={() => {}} />);
    expect(screen.getByRole('textbox')).toHaveAttribute('id', 'accent');
  });
});
