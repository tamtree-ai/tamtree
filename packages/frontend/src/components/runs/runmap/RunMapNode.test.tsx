import { ReactFlowProvider } from '@xyflow/react';
import type { ComponentProps } from 'react';
import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { RunMapNode, type RunMapNodeData } from './RunMapNode';
import type { RunMapCard } from './run-map';

const card = (overrides: Partial<RunMapCard> = {}): RunMapCard => ({
  id: 'pay',
  name: 'Pay',
  type: 'tamtree.set',
  state: 'succeeded',
  position: { x: 0, y: 0 },
  ...overrides,
});

/** Spelled out rather than `Partial<RunMapNodeData>`: that type extends
 *  `Record<string, unknown>` — React Flow's constraint on node data — and a
 *  `Partial` of an index signature is not a type TypeScript will spread. */
interface Overrides {
  card?: RunMapCard;
  runFinished?: boolean;
  selected?: boolean;
  onSelect?: (nodeId: string) => void;
}

function mount(data: Overrides = {}) {
  const props: RunMapNodeData = {
    card: card(),
    runFinished: true,
    selected: false,
    onSelect: vi.fn(),
    ...data,
  };
  render(
    <ReactFlowProvider>
      {/* The node component only reads `data`; the rest of `NodeProps` is
          React Flow's and irrelevant to what this draws. */}
      <RunMapNode {...({ data: props } as unknown as ComponentProps<typeof RunMapNode>)} />
    </ReactFlowProvider>,
  );
  return props;
}

describe('RunMapNode', () => {
  it('says its state in words, not only in colour (§4.4)', () => {
    mount({ card: card({ state: 'failed' }) });
    expect(screen.getByRole('button', { name: /Pay/ })).toHaveTextContent('Failed');
  });

  it('is a real button, and says which step the reader is on', () => {
    mount({ selected: true });
    expect(screen.getByRole('button')).toHaveAttribute('aria-current', 'true');
  });

  it('calls back with the node id the workspace selects by', () => {
    const props = mount();
    screen.getByRole('button').click();
    expect(props.onSelect).toHaveBeenCalledWith('pay');
  });

  it('dims a step the run went around rather than hiding it (§4.2)', () => {
    // The shape of the whole workflow is what the map is for: a run that took
    // one of two branches is only legible if the other one is on screen to
    // have not been taken.
    mount({ card: card({ id: 'decline', name: 'Decline', state: 'skipped' }) });
    const button = screen.getByRole('button');
    expect(button.className).toContain('opacity-60');
    expect(button).toHaveTextContent('Skipped');
  });

  it('says how many passes a loop ran, which the tree needs opening to show', () => {
    mount({ card: card({ id: 'batch', name: 'Batch', passes: 3 }) });
    expect(screen.getByRole('button')).toHaveTextContent('3 passes');
  });

  it('pluralises a single pass', () => {
    mount({ card: card({ id: 'batch', name: 'Batch', passes: 1 }) });
    expect(screen.getByRole('button')).toHaveTextContent('1 pass');
  });

  it('reads an unreached step differently once the run is over', () => {
    mount({ card: card({ state: 'idle' }), runFinished: false });
    expect(screen.getByRole('button')).toHaveTextContent('Queued');
  });
});
