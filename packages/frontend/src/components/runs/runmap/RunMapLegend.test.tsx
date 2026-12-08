import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { RunMapLegend } from './RunMapLegend';

describe('RunMapLegend', () => {
  it('explains only the states this run actually put on the map', () => {
    render(<RunMapLegend states={['succeeded', 'succeeded', 'skipped']} runFinished />);
    expect(screen.getByText('Done')).toBeInTheDocument();
    expect(screen.getByText('Skipped')).toBeInTheDocument();
    expect(screen.queryByText('Failed')).not.toBeInTheDocument();
    expect(screen.queryByText('Running')).not.toBeInTheDocument();
  });

  it('uses the words the tiles use, not a second set', () => {
    // `cardStateWord` reads the same absence two ways, and the legend has to
    // agree with the tooltip on the tile beside it.
    render(<RunMapLegend states={['idle']} runFinished={false} />);
    expect(screen.getByText('Queued')).toBeInTheDocument();
  });

  it('folds two states that resolve to one sentence into one entry', () => {
    render(<RunMapLegend states={['skipped', 'skipped']} runFinished />);
    expect(screen.getAllByText('Skipped')).toHaveLength(1);
  });

  it('explains the connector label, which the canvas has never printed', () => {
    render(<RunMapLegend states={['succeeded']} runFinished />);
    expect(
      screen.getByText('The number on an arrow is how many items moved to the next step.'),
    ).toBeInTheDocument();
  });

  it('on a crew’s map, calls an idle member not asked and explains the lines', () => {
    render(<RunMapLegend states={['succeeded', 'idle']} runFinished crew />);
    expect(screen.getByText('Not asked')).toBeInTheDocument();
    expect(screen.queryByText('Didn’t run')).not.toBeInTheDocument();
    expect(
      screen.getByText('A line to a member says how many times the lead asked it.'),
    ).toBeInTheDocument();
  });

  it('draws nothing for a map with no tiles on it', () => {
    const { container } = render(<RunMapLegend states={[]} runFinished />);
    expect(container).toBeEmptyDOMElement();
  });
});
