import { render } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { CardGrid } from './card-grid';

describe('CardGrid', () => {
  it('sets the auto-fill min width via --min, defaulting to 19rem', () => {
    const { container } = render(
      <CardGrid>
        <div>a</div>
      </CardGrid>,
    );
    const grid = container.firstElementChild as HTMLElement;
    expect(grid.className).toContain('grid-cols-[repeat(auto-fill,minmax(var(--min),1fr))]');
    expect(grid.style.getPropertyValue('--min')).toBe('19rem');
  });

  it('accepts a caller-supplied minimum width', () => {
    const { container } = render(
      <CardGrid minWidth="11rem">
        <div>a</div>
      </CardGrid>,
    );
    const grid = container.firstElementChild as HTMLElement;
    expect(grid.style.getPropertyValue('--min')).toBe('11rem');
  });
});
