import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { FlowKindIcon } from './FlowKindIcon';

describe('FlowKindIcon', () => {
  it('marks both kinds with a named glyph and no visible word', () => {
    const { container } = render(
      <>
        <FlowKindIcon kind="pipeline" />
        <FlowKindIcon kind="crew" />
      </>,
    );
    expect(screen.getByRole('img', { name: 'Step-by-step workflow' })).toBeInTheDocument();
    expect(screen.getByRole('img', { name: 'AI crew' })).toBeInTheDocument();
    expect(container.textContent).toBe('');
  });
});
