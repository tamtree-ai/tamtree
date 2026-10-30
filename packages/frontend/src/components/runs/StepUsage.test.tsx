import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { StepUsage, reuseLabel } from './StepUsage';

describe('reuseLabel (resume-plan R10)', () => {
  it('names the stand-in a step replayed', () => {
    expect(reuseLabel({ source: 'recorded', fromRunId: '01a17d38-2516-7ff0-ad3e-507266e8f61d' })).toBe(
      'reused from run #e8f61d',
    );
    expect(reuseLabel({ source: 'recorded' })).toBe('reused, not re-run');
    expect(reuseLabel({ source: 'case' })).toBe('from the test case, not re-run');
    expect(reuseLabel({ source: 'pinned' })).toBe('pinned, not re-run');
    expect(reuseLabel(undefined)).toBe('pinned, not re-run');
  });
});

describe('StepUsage on a stand-in', () => {
  it('says a reused output no longer matches its step', () => {
    render(
      <StepUsage
        node={{ pinned: true, reuse: { source: 'recorded', fromRunId: 'run-e8f61d', stale: true } }}
      />,
    );
    const usage = screen.getByTestId('step-usage');
    expect(usage).toHaveTextContent('reused from run #e8f61d (changed since)');
    expect(usage).toHaveAttribute('title', 'Reused although this step or its input had changed since that run.');
  });

  it('keeps a pin’s line for a row written before the provenance columns', () => {
    render(<StepUsage node={{ pinned: true }} />);
    expect(screen.getByTestId('step-usage')).toHaveTextContent('pinned, not re-run');
    expect(screen.getByTestId('step-usage')).not.toHaveAttribute('title');
  });
});
