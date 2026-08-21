import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { RunAnnouncer } from './RunAnnouncer';

const region = () => screen.getByTestId('run-announcer');

describe('RunAnnouncer', () => {
  it('is a polite live region, present before it has anything to say', () => {
    // The element has to exist in the accessibility tree *before* its text
    // arrives, or the change that fills it is not a change to a live region —
    // it is a live region appearing, which several screen readers ignore.
    render(<RunAnnouncer sentence="Running Enrich with AI. 1 step finished so far." />);
    expect(region()).toHaveAttribute('aria-live', 'polite');
    expect(region()).toHaveTextContent('');
  });

  it('says nothing about the state the reader arrived in', () => {
    // Opening a finished run should not announce that it is finished: the hero,
    // the badge and the stat strip all already say so, and reading it aloud on
    // load reports as news something that happened before anyone was here.
    const { rerender } = render(<RunAnnouncer sentence="Done. 5 steps finished." />);
    rerender(<RunAnnouncer sentence="Done. 5 steps finished." />);
    expect(region()).toHaveTextContent('');
  });

  it('announces the first change, and every one after it', () => {
    const { rerender } = render(<RunAnnouncer sentence="Running Fetch orders. 0 steps finished so far." />);
    expect(region()).toHaveTextContent('');

    rerender(<RunAnnouncer sentence="Running Enrich with AI. 1 step finished so far." />);
    expect(region()).toHaveTextContent('Running Enrich with AI. 1 step finished so far.');

    rerender(<RunAnnouncer sentence="Waiting for you. Approve this refund? needs a decision." />);
    expect(region()).toHaveTextContent('Waiting for you. Approve this refund? needs a decision.');
  });

  it('takes no baseline until the facts behind the sentence have arrived', () => {
    // What the browser found: the page renders on the run row alone, so the
    // first sentence is composed over an empty step list and the steps landing
    // a moment later reads as a change. Opening a run that finished days ago
    // announced "Done. 4 steps finished."
    const { rerender } = render(<RunAnnouncer ready={false} sentence="Done." />);
    rerender(<RunAnnouncer ready={false} sentence="Done. 4 steps finished." />);
    rerender(<RunAnnouncer ready sentence="Done. 4 steps finished." />);
    expect(region()).toHaveTextContent('');
  });

  it('still announces what happens after the page has settled', () => {
    const { rerender } = render(<RunAnnouncer ready={false} sentence="Running. No step has started yet." />);
    rerender(<RunAnnouncer ready sentence="Running Fetch orders. 0 steps finished so far." />);
    expect(region()).toHaveTextContent('');
    rerender(<RunAnnouncer ready sentence="Done. 2 steps finished." />);
    expect(region()).toHaveTextContent('Done. 2 steps finished.');
  });

  it('keeps speaking when a run returns to the sentence it arrived on', () => {
    // running → waiting → running. The third state is the same sentence as the
    // first, and it is still news: the run started moving again.
    const running = 'Running Approve the refund. 1 step finished so far.';
    const { rerender } = render(<RunAnnouncer sentence={running} />);
    rerender(<RunAnnouncer sentence="Waiting for you. Approve this refund? needs a decision." />);
    rerender(<RunAnnouncer sentence={running} />);
    expect(region()).toHaveTextContent(running);
  });
});
