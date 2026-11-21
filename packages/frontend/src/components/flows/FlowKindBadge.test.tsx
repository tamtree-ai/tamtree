import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { FlowKindBadge } from './FlowKindBadge';

describe('FlowKindBadge', () => {
  it('marks both kinds in words, each with its own glyph', () => {
    const { container } = render(
      <>
        <FlowKindBadge kind="pipeline" />
        <FlowKindBadge kind="crew" />
      </>,
    );
    expect(screen.getByText('Step-by-step')).toBeInTheDocument();
    expect(screen.getByText('AI crew')).toBeInTheDocument();
    expect(container.querySelectorAll('svg')).toHaveLength(2);
  });
});
