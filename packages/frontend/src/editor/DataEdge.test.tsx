/**
 * `DataEdge` is exercised directly rather than through `<ReactFlow>`: React
 * Flow only renders an edge once it knows where both handles are, and jsdom
 * measures nothing, so a mounted flow renders zero edges. The component's own
 * contract — tokens per run state, the animation as a *class*, the arrowhead,
 * the port chip — is what matters here; that it is wired up at all is covered
 * by `FlowCanvas.test.tsx` and the e2e spec.
 */

import { Position, ReactFlowProvider } from '@xyflow/react';
import { render } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { DataEdge, EDGE_TYPES, type DataEdgeData } from './DataEdge';

const BASE = {
  id: 'a->b',
  source: 'a',
  target: 'b',
  sourceX: 0,
  sourceY: 0,
  targetX: 200,
  targetY: 0,
  sourcePosition: Position.Right,
  targetPosition: Position.Left,
} as const;

function renderEdge(data: DataEdgeData = {}, selected = false) {
  const result = render(
    <ReactFlowProvider>
      <svg>
        {/* eslint-disable-next-line @typescript-eslint/no-explicit-any */}
        <DataEdge {...(BASE as any)} data={data} selected={selected} />
      </svg>
      {/* The portal target `EdgeLabelRenderer` writes into. */}
      <div className="react-flow__edgelabel-renderer" />
    </ReactFlowProvider>,
  );
  return result;
}

const path = (container: HTMLElement) =>
  container.querySelector<SVGPathElement>('.react-flow__edge-path')!;

describe('DataEdge', () => {
  it('is registered under the type every edge is tagged with', () => {
    expect(EDGE_TYPES.data).toBe(DataEdge);
  });

  it('draws its own arrowhead', () => {
    const { container } = renderEdge();
    expect(container.querySelector('marker')).not.toBeNull();
    expect(path(container).getAttribute('marker-end')).toBe('url(#tamtree-arrow-a->b)');
  });

  it('reads the resting edge tokens by default', () => {
    const { container } = renderEdge();
    expect(path(container).style.stroke).toBe('var(--edge)');
    expect(path(container).style.strokeWidth).toBe('var(--edge-w)');
  });

  it('darkens and thickens once a run has traversed it', () => {
    const { container } = renderEdge({ runState: 'done' });
    expect(path(container).style.stroke).toBe('var(--edge-done)');
    expect(path(container).style.strokeWidth).toBe('var(--edge-w-done)');
  });

  /* The animation is a class, not an inline style, so `prefers-reduced-motion`
     in tokens.css can switch it off — an inline `animation` would win over the
     media query and there would be no way to stop it. */
  it('marks the live edge with a class the reduced-motion rule can reach', () => {
    const { container } = renderEdge({ runState: 'flowing' });
    expect(path(container).classList.contains('tamtree-edge-flowing')).toBe(true);
    expect(path(container).style.stroke).toBe('var(--brand)');
    expect(path(container).style.strokeWidth).toBe('var(--edge-w-hot)');
    expect(path(container).style.animation).toBe('');
  });

  it('dims the branch not taken without hiding it', () => {
    const { container } = renderEdge({ runState: 'untaken' });
    expect(Number(path(container).style.opacity)).toBeLessThan(1);
    expect(Number(path(container).style.opacity)).toBeGreaterThan(0);
  });

  it('takes the brand colour when selected, whatever the run said', () => {
    const { container } = renderEdge({ runState: 'done' }, true);
    expect(path(container).style.stroke).toBe('var(--brand)');
  });

  /* The port chip goes through `EdgeLabelRenderer`, which portals into a
     container only a mounted `<ReactFlow>` provides — and a mounted flow
     renders no edges in jsdom (see the header). So the *decision* is tested in
     `edge-run-state.test.ts` (`edgePortLabel`) and the *rendering* in
     `e2e/canvas-v4-pr3.spec.ts`, against a real If node. */

  /* Right angles, not a bezier: a workflow is a diagram, and orthogonal
     routing is what makes parallel branches stay parallel. */
  it('routes orthogonally', () => {
    const { container } = renderEdge();
    const d = path(container).getAttribute('d')!;
    expect(d).toContain('L'); // straight runs
    expect(d).not.toContain('C'); // no cubic bezier
  });
});
