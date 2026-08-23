import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { RunProgressTrack, SEGMENTED_MAX_STEPS } from './RunProgressTrack';
import type { RunProgress } from './run-hero';

function progress(total: number, done: number): RunProgress {
  return {
    segments: Array.from({ length: total }, (_, i) => ({
      id: `step-${i}`,
      name: `Step ${i + 1}`,
      state: i < done ? 'succeeded' : 'idle',
    })),
    done,
    total,
    label: `${done} of ${total} steps`,
  };
}

describe('RunProgressTrack', () => {
  it('is one control to assistive tech, whatever it is drawing', () => {
    render(<RunProgressTrack progress={progress(6, 6)} status="succeeded" />);
    const bar = screen.getByRole('progressbar');
    expect(bar).toHaveAttribute('aria-valuenow', '6');
    expect(bar).toHaveAttribute('aria-valuemax', '6');
    expect(bar).toHaveAttribute('aria-valuetext', '6 of 6 steps');
  });

  it('says the same fact in words beside the colour', () => {
    render(<RunProgressTrack progress={progress(6, 3)} status="failed" />);
    expect(screen.getByText('3 of 6 steps')).toBeInTheDocument();
  });

  it('draws one segment per step up to the readable limit', () => {
    const { container } = render(
      <RunProgressTrack progress={progress(SEGMENTED_MAX_STEPS, 10)} status="running" />,
    );
    expect(container.querySelectorAll('[role=progressbar] > span')).toHaveLength(
      SEGMENTED_MAX_STEPS,
    );
  });

  it('D-P4: past it, one proportional bar keeping the same label', () => {
    const { container } = render(
      <RunProgressTrack progress={progress(SEGMENTED_MAX_STEPS + 1, 20)} status="running" />,
    );
    const fills = container.querySelectorAll('[role=progressbar] > span');
    expect(fills).toHaveLength(1);
    expect((fills[0] as HTMLElement).style.width).toBe('49%');
    expect(screen.getByText(`20 of ${SEGMENTED_MAX_STEPS + 1} steps`)).toBeInTheDocument();
  });

  it('a run with no steps yet draws nothing rather than an empty rail', () => {
    const { container } = render(<RunProgressTrack progress={progress(0, 0)} status="idle" />);
    expect(container).toBeEmptyDOMElement();
  });
});
