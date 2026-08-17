import { fireEvent, render, screen } from '@testing-library/react';
import type { ReactElement } from 'react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it } from 'vitest';

import { newRunProgress, type RunProgress } from './run';
import { RunChip } from './RunChip';

const T0 = 1_700_000_000_000;

function progress(overrides: Partial<RunProgress> = {}): RunProgress {
  return { ...newRunProgress('run-1', 2, T0), ...overrides };
}

function mount(ui: ReactElement) {
  return render(<MemoryRouter>{ui}</MemoryRouter>);
}

function openDetails() {
  fireEvent.pointerDown(screen.getByRole('button', { name: 'Run details' }), {
    button: 0,
    pointerType: 'mouse',
  });
}

describe('RunChip', () => {
  it('ticks elapsed on the rail while a run is in flight, with no dropdown', () => {
    mount(<RunChip progress={progress()} />);
    expect(screen.getByRole('status')).toHaveTextContent(/of 2 steps/);
    expect(screen.queryByRole('button', { name: 'Run details' })).not.toBeInTheDocument();
  });

  it('shows a short succeeded headline and hides the facts until the menu opens', () => {
    mount(
      <RunChip
        progress={progress({
          status: 'succeeded',
          endedAt: T0 + 8_000,
          nodes: {
            a: {
              status: 'succeeded',
              outputRef: null,
              durationMs: 4_000,
              stepStatus: 'succeeded',
              error: null,
              startedAt: null,
            },
            b: {
              status: 'succeeded',
              outputRef: null,
              durationMs: 4_000,
              stepStatus: 'succeeded',
              error: null,
              startedAt: null,
            },
          },
        })}
      />,
    );
    expect(screen.getByRole('status')).toHaveTextContent('Run succeeded');
    expect(screen.queryByText('8s · 2 of 2 steps')).not.toBeInTheDocument();
    expect(screen.queryByRole('menuitem', { name: 'View details' })).not.toBeInTheDocument();

    openDetails();
    expect(screen.getByText('8s · 2 of 2 steps')).toBeInTheDocument();
    expect(screen.getByRole('menuitem', { name: 'View details' })).toBeInTheDocument();
  });

  it('keeps a failure message out of the rail and in the dropdown', () => {
    mount(
      <RunChip
        progress={progress({
          status: 'failed',
          endedAt: T0 + 5_000,
          error: 'An internal error occurred while running this step.',
        })}
      />,
    );
    expect(screen.getByRole('status')).toHaveTextContent('Run failed');
    expect(
      screen.queryByText('An internal error occurred while running this step.'),
    ).not.toBeInTheDocument();

    openDetails();
    expect(
      screen.getByText('An internal error occurred while running this step.'),
    ).toBeInTheDocument();
    expect(screen.getByText(/5s/)).toBeInTheDocument();
  });

  it('surfaces a trigger error the same way when no run ever started', () => {
    mount(<RunChip triggerError="Monthly budget reached" />);
    expect(screen.getByRole('status')).toHaveTextContent('Run failed');
    openDetails();
    expect(screen.getByText('Monthly budget reached')).toBeInTheDocument();
    expect(screen.queryByRole('menuitem', { name: 'View details' })).not.toBeInTheDocument();
  });

  /* A7. The bug: a run whose stream died at step 3 of 5 kept spinning its icon
     over a number that would never change again, indistinguishable from a step
     legitimately taking a while. The freeze is correct — with no news, the last
     news is all there is — but it has to say so, and the spinner has to stop,
     because a spinner over a frozen number is exactly "stale state shown as
     current". */
  it('says the connection dropped rather than spinning over a frozen count', () => {
    mount(<RunChip progress={progress({ connection: 'lost' })} />);
    const chip = screen.getByRole('status');
    expect(chip).toHaveTextContent(/^Reconnecting · /);
    // The last progress we had is still shown — it is still the best answer.
    expect(chip).toHaveTextContent(/of 2 steps/);
    expect(chip.querySelector('.animate-spin')).toBeNull();
  });

  /* It is a statement about this view's evidence, not about the run: the run
     on the server is unaffected by our socket, so a dropped connection must
     never colour or word itself as a failure. */
  it('does not dress a dropped connection as a failed run', () => {
    mount(<RunChip progress={progress({ connection: 'lost' })} />);
    const chip = screen.getByRole('status');
    expect(chip.className).not.toContain('danger');
    expect(chip).not.toHaveTextContent(/failed/i);
  });

  it('spins again once the stream is back', () => {
    mount(<RunChip progress={progress({ connection: 'live' })} />);
    expect(screen.getByRole('status').querySelector('.animate-spin')).not.toBeNull();
  });

  /* E5. `1 of 2` has to be read and divided before it means anything; a bar
     half way along has already been read. It advances by completed steps, so
     it stops where the run stopped rather than racing to full. */
  it('draws the step count as a proportion, not only as a fraction', () => {
    const { container } = mount(
      <RunChip
        progress={progress({
          nodes: {
            a: {
              status: 'succeeded',
              outputRef: null,
              durationMs: 100,
              stepStatus: 'succeeded',
              error: null,
              startedAt: null,
            },
          },
        })}
      />,
    );
    const fill = container.querySelector<HTMLElement>('[aria-hidden] > span');
    expect(fill?.style.width).toBe('50%');
  });

  /* One `progressbar` role on screen, and it is the canvas hairline. Two would
     have a screen reader announce the same run twice, and the count is already
     in the chip's own text. */
  it('leaves the progressbar role to the canvas hairline', () => {
    mount(<RunChip progress={progress()} />);
    expect(screen.queryByRole('progressbar')).not.toBeInTheDocument();
  });

  /* E5: "it failed" is never the whole question — "where" follows it every
     time, and the run already knows. */
  it('names the step a run failed at', () => {
    mount(
      <RunChip
        progress={progress({
          status: 'failed',
          endedAt: T0 + 5_000,
          nodes: {
            even: {
              status: 'failed',
              outputRef: null,
              durationMs: 100,
              stepStatus: 'failed',
              error: 'boom',
              startedAt: null,
            },
          },
        })}
      />,
    );
    expect(screen.getByRole('status')).toHaveTextContent('Failed at "even"');
  });
});
