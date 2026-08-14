import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { Input, fieldClass } from './input';

describe('the field recipe', () => {
  it('exists once — Input composes the export rather than restating it', () => {
    render(<Input aria-label="Name" />);
    const el = screen.getByLabelText('Name');
    for (const token of fieldClass.split(' ')) {
      expect(el.className.split(' ')).toContain(token);
    }
  });

  it('focuses in one hue per state, not danger inside an ember halo', () => {
    // The defect this pins: an invalid field drew `--danger` on its border and
    // `--brand-ring` as its focus halo at the same moment, and the halo is the
    // larger and more visible of the two. Measured, not eyeballed — a
    // screenshot read of this same field produced a confidently wrong answer.
    expect(fieldClass).toContain('focus:border-focus');
    expect(fieldClass).toContain('focus:shadow-[0_0_0_3px_var(--focus-ring)]');
    expect(fieldClass).toContain(
      'aria-[invalid=true]:focus:shadow-[0_0_0_3px_var(--danger-ring)]',
    );
    expect(fieldClass).toContain('aria-[invalid=true]:focus:border-danger');
    // And no brand hue survives anywhere in the recipe — the ember ring is the
    // thing being kept out, not just the specific class that drew it.
    expect(fieldClass).not.toContain('brand');
  });
});
