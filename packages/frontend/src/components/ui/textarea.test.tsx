import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { fieldClass } from './input';
import { Textarea } from './textarea';

describe('Textarea', () => {
  it('wears the shared field recipe rather than a copy of it', () => {
    render(<Textarea aria-label="Instructions" />);
    const el = screen.getByLabelText('Instructions');
    // Every class in the canonical recipe, not a lookalike: this is the
    // assertion that would have caught the twenty divergent copies.
    for (const token of fieldClass.split(' ')) {
      expect(el.className.split(' ')).toContain(token);
    }
  });

  it('resizes on one axis only, so it cannot overflow its grid track', () => {
    render(<Textarea aria-label="Instructions" />);
    expect(screen.getByLabelText('Instructions').className).toContain('resize-y');
  });
});
