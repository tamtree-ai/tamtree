import { ReactFlowProvider } from '@xyflow/react';
import type { ComponentProps } from 'react';
import { cleanup, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { RunMapNode, type RunMapNodeData } from './RunMapNode';
import type { RunMapCard } from './run-map';

const card = (overrides: Partial<RunMapCard> = {}): RunMapCard => ({
  id: 'pay',
  name: 'Pay',
  type: 'tamtree.set',
  state: 'succeeded',
  position: { x: 0, y: 0 },
  inPorts: [{ name: 'main', type: 'main', required: true }],
  outPorts: [{ name: 'main', type: 'main', required: false }],
  ...overrides,
});

/** A crew member's tile (K1): not a node of the definition, one way in. */
const member = (overrides: Partial<RunMapCard> = {}): RunMapCard =>
  card({ id: 'member:a:0', type: 'crew_member', outPorts: [], ...overrides });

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
  /* §4.4 — never colour alone. On a 60px tile the word has nowhere to go, so
     the three carriers are the tile's colour, the corner badge's **shape**, and
     the state in the accessible name. That is the canvas's own arrangement, and
     drawing the canvas's tile is the point of this component (F3). */
  it('names its state to a reader who cannot see the colour', () => {
    mount({ card: card({ state: 'failed' }) });
    expect(screen.getByRole('button', { name: 'Pay — Failed' })).toBeInTheDocument();
  });

  it('draws the canvas tile, not a card of its own: 60px, and the name below it', () => {
    mount();
    const box = screen.getByRole('button');
    /* The **node box** is the tile, which is what keeps the ports on the
       tile's edges — see `step-tile.tsx`. The tile itself fills it, so its own
       size is `h-full w-full` rather than a second copy of the number. */
    expect(box.style.width).toBe('60px');
    expect(box.style.height).toBe('60px');
    const tile = box.firstElementChild as HTMLElement;
    expect(tile.className).toContain('h-full');
    expect(tile.style.borderRadius).toBe('18px');
    // The name is a sibling *after* the tile — the canvas's label-below, not a
    // label beside a glyph.
    expect(box.lastElementChild).toHaveTextContent('Pay');
  });

  /* The fix for a gate whose two branches left from one pixel and read as a
     single line that forked later. React Flow anchors an edge to a *named*
     handle, so one anonymous handle per side is one anchor per side however
     many ports the step has — and `offsetPercent` is what spreads them down
     the edge on the canvas. Same handles, same ids, same offsets here. */
  it('gives every connected port its own handle, at the canvas’s ids and spread', () => {
    mount({
      card: card({
        name: 'Gate',
        outPorts: [
          { name: 'approved', type: 'main', required: false },
          { name: 'rejected', type: 'main', required: false },
        ],
      }),
    });
    const handles = Array.from(document.querySelectorAll('.react-flow__handle'));
    const ids = handles.map((handle) => handle.getAttribute('data-handleid'));
    expect(ids).toEqual(['in-main', 'out-approved', 'out-rejected']);
    // A third and two thirds down the right edge — never the same pixel.
    const outs = handles.filter((handle) => handle.getAttribute('data-handleid')?.startsWith('out-'));
    expect(outs.map((handle) => (handle as HTMLElement).style.top)).toEqual([
      '33.33333333333333%',
      '66.66666666666666%',
    ]);
  });

  /* The design's rule, and the one it states in its own words: *success is the
     expected outcome — it is marked, not shouted*. A washed badge is what lets
     the one failure on a map of forty finished tiles be found without reading
     any of them, so it is worth a test rather than a comment. */
  it('washes the badge on the outcomes nobody has to act on, and fills the rest', () => {
    mount();
    expect(screen.getByTitle('Done').className).not.toContain('text-white');
    expect(screen.getByTitle('Done').style.background).toContain('var(--surface)');
    cleanup();

    mount({ card: card({ state: 'failed' }) });
    expect(screen.getByTitle('Failed').className).toContain('text-white');
    expect(screen.getByTitle('Failed').style.background).toBe('var(--danger)');
  });

  it('prints how long the step took — the number a map of a run can give', () => {
    mount({ card: card({ durationMs: 1200 }) });
    expect(screen.getByRole('button')).toHaveTextContent('1.2 s');
  });

  it('says why there is no duration rather than printing nothing', () => {
    mount({ card: card({ state: 'running' }) });
    expect(screen.getByRole('button')).toHaveTextContent('running…');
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
    // The canvas's own dim for the branch not taken, borrowed rather than
    // restated — `STATE_CLASS.skipped`.
    expect((button.firstElementChild as HTMLElement).className).toContain('opacity-[.42]');
    expect(button).toHaveAccessibleName('Decline — Skipped');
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
    expect(screen.getByRole('button')).toHaveAccessibleName('Pay — Queued');
    mount({ card: card({ state: 'idle' }), runFinished: true });
    expect(screen.getAllByRole('button').at(-1)).toHaveAccessibleName('Pay — Didn’t run');
  });

  it('names an unreached step under its tile in the legend’s word (W4)', () => {
    mount({ card: card({ state: 'queued' }), runFinished: false });
    expect(screen.getByRole('button')).toHaveTextContent('queued');
    expect(screen.getByRole('button')).not.toHaveTextContent('not started');
    cleanup();
    mount({ card: card({ state: 'idle' }), runFinished: true });
    expect(screen.getByRole('button')).toHaveTextContent('didn’t run');
  });

  it('reads an idle member as not asked, not as a step that did not run (K1)', () => {
    mount({ card: member({ name: 'Writer', state: 'idle', member: { asked: 0 } }) });
    expect(screen.getByRole('button', { name: 'Writer — Not asked' })).toBeInTheDocument();
    expect(screen.getByText('not asked')).toBeInTheDocument();
  });

  it('prints an asked member’s time under its name', () => {
    mount({ card: member({ name: 'Researcher', durationMs: 3200, member: { asked: 1 } }) });
    expect(screen.getByRole('button', { name: 'Researcher — Done' })).toBeInTheDocument();
    expect(screen.queryByText('not asked')).not.toBeInTheDocument();
  });
});
