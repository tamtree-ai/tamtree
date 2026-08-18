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

import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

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
