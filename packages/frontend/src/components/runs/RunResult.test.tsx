import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { RunResult, outputPreview } from './RunResult';

const items = (n: number) => Array.from({ length: n }, (_, i) => ({ json: { id: i + 1 } }));

describe('outputPreview (C8)', () => {
  it('shows a single item as itself, not as a list of one', () => {
    expect(outputPreview([['main', items(1)]])).toEqual({
      text: JSON.stringify({ id: 1 }, null, 2),
      note: '1 item.',
    });
  });

  it('shows the first few items and says how many there are', () => {
    const preview = outputPreview([['main', items(5)]])!;
    expect(JSON.parse(preview.text)).toHaveLength(3);
    expect(preview.note).toBe('5 items, the first 3 shown.');
  });

  it('names a port other than main, and the outputs it left out', () => {
    expect(outputPreview([['approved', items(2)], ['rejected', items(1)]])!.note).toBe(
      '2 items on approved. 1 more output in the steps below.',
    );
  });

  it('has nothing to preview when nothing came out', () => {
    expect(outputPreview([])).toBeNull();
  });
});

describe('RunResult', () => {
  it('puts what a crew was asked above the lead’s answer', () => {
    render(<RunResult kind="crew" asked="Which market?" answer="**Europe**, first." />);
    expect(screen.getByRole('heading', { name: 'The answer' })).toBeInTheDocument();
    expect(screen.getByText('Which market?')).toBeInTheDocument();
    expect(screen.getByText('Europe').tagName).toBe('STRONG');
  });

  it('draws nothing for a workflow that produced nothing', () => {
    const { container } = render(<RunResult kind="workflow" ports={[]} />);
    expect(container).toBeEmptyDOMElement();
  });
});
