/**
 * A7 — the drawer says which of the two things on screen the tiles are.
 *
 * The canvas is always the *draft*. A pinned run may have executed a published
 * version instead, and once any run can be pinned that gap stops being
 * theoretical: a step in the tree may have no tile, and a tile may not have
 * existed when the run went through. The tree already handles that correctly
 * and quietly — a row may only claim a canvas selection when its step is on
 * this canvas — so nothing breaks. What was missing was anyone *saying* it,
 * which is what leaves "why is this step not clickable" unanswered.
 */

import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { RunHeadline } from './RunHeadline';

const NOW = Date.parse('2026-08-17T12:00:00Z');

describe('RunHeadline — version honesty', () => {
  it('names the version a run executed when the canvas is not showing it', () => {
    render(
      <RunHeadline label="#01a00f" status="succeeded" runFinished ranOnVersion={3} now={NOW} />,
    );
    expect(screen.getByText('ran on v3 · canvas shows the draft')).toBeInTheDocument();
  });

  it('says nothing when there is no disagreement to report', () => {
    // A manual test ran the draft — which is exactly what the canvas holds, so
    // a chip here would be noise dressed as a caveat.
    render(<RunHeadline label="#01a00f" status="succeeded" runFinished now={NOW} />);
    expect(screen.queryByText(/canvas shows the draft/)).toBeNull();
  });

  it('still answers the questions it always did', () => {
    render(
      <RunHeadline
        label="#01a00f"
        startedIso="2026-08-17T09:00:00Z"
        status="failed"
        runFinished
        durationMs={1_400}
        itemsOut={5}
        now={NOW}
      />,
    );
    expect(screen.getByText('#01a00f')).toBeInTheDocument();
    expect(screen.getByText('3h ago')).toBeInTheDocument();
    // A word and a colour, never colour alone.
    expect(screen.getByText('Failed')).toBeInTheDocument();
  });
});

/* §2.3 / §2.6 — two facts the drawer holds on every run and has never shown.
   Both go in the headline rather than in expanded mode's fold because the
   headline is what a *collapsed* drawer still prints: a cost you can only see
   expanded is a cost you go and look up. */
describe('RunHeadline — what it cost, and what the checks did', () => {
  it('prints the cost, and the verdict when it is not clean', () => {
    render(
      <RunHeadline
        label="#01a00f"
        status="succeeded"
        runFinished
        costUsd={0.0042}
        trustStatus="blocked"
        now={NOW}
      />,
    );
    expect(screen.getByText('$0.0042')).toBeInTheDocument();
    // The verdict is independent of the status beside it: this run was blocked
    // *and* succeeded, because the platform substituted a refusal and the flow
    // carried on. A header showing only one of the two shows half the outcome.
    expect(screen.getByText('Done')).toBeInTheDocument();
    expect(screen.getByText('Blocked')).toBeInTheDocument();
  });

  it('says nothing about a run that spent nothing and was flagged for nothing', () => {
    render(
      <RunHeadline
        label="#01a00f"
        status="succeeded"
        runFinished
        costUsd={0}
        trustStatus="clean"
        now={NOW}
      />,
    );
    // Not `free`, and not a `Clean` badge: a fact that never varies never
    // informs, and this line is five facts long already.
    expect(screen.queryByText(/^free$/i)).toBeNull();
    expect(screen.queryByText(/\$/)).toBeNull();
    expect(screen.queryByText('Clean')).toBeNull();
  });

  /* Version clarity D2b: the version a run used, one click away. */
  it('offers to view the version the run executed', () => {
    const onViewVersion = vi.fn();
    render(
      <RunHeadline
        label="#01a00f"
        status="succeeded"
        runFinished
        ranOnVersion={3}
        onViewVersion={onViewVersion}
        now={NOW}
      />,
    );
    fireEvent.click(screen.getByRole('button', { name: 'View v3' }));
    expect(onViewVersion).toHaveBeenCalledWith(3);
  });
});
