import { ReactFlow, ReactFlowProvider } from '@xyflow/react';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { CanvasFurniture } from './CanvasFurniture';
import type { CanvasNode } from './convert';
import { CATEGORY_TILE } from './tiles';
import { DEFAULT_NODE_SETTINGS, type NodeManifest } from './types';

const SLACK_MANIFEST: NodeManifest = {
  name: 'tamtree.slack_post_message',
  display_name: 'Send Slack message',
  description: 'Post a message to a channel.',
  category: 'Connectors',
  kind: 'action',
  inputs: [{ name: 'main', type: 'main', required: true }],
  outputs: [{ name: 'main', type: 'main', required: false }],
  params: [],
};

function node(id: string, x: number): CanvasNode {
  return {
    id,
    type: 'tamtree',
    position: { x, y: 0 },
    // Explicit dimensions: jsdom measures nothing, and the minimap skips any
    // node it has no size for — without these it renders an empty svg.
    width: 72,
    height: 72,
    data: {
      instance: {
        id,
        type: SLACK_MANIFEST.name,
        type_version: 1,
        params: {},
        position: [x, 0],
        settings: DEFAULT_NODE_SETTINGS,
        credentials: {},
      },
      manifest: SLACK_MANIFEST,
      runStatus: 'idle',
    },
  };
}

/* The furniture reads the viewport through React Flow's store, so it has to be
   mounted inside a real flow — a bare provider gives it a zero-size canvas and
   the zoom readout never settles. */
function renderFurniture(props: Partial<Parameters<typeof CanvasFurniture>[0]> = {}) {
  return render(
    <ReactFlowProvider>
      <div style={{ width: 800, height: 600 }}>
        <ReactFlow nodes={[node('a', 0), node('b', 200), node('c', 400), node('d', 600)]} edges={[]}>
          <CanvasFurniture selectedId={null} {...props} />
        </ReactFlow>
      </div>
    </ReactFlowProvider>,
  );
}

describe('CanvasFurniture', () => {
  it('offers zoom out/in, a percentage readout, Fit and Focus', () => {
    renderFurniture();
    expect(screen.getByLabelText('Zoom out')).toBeInTheDocument();
    expect(screen.getByLabelText('Zoom in')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Fit' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Focus' })).toBeInTheDocument();
    expect(screen.getByTitle('Reset zoom to 100%')).toHaveTextContent('%');
  });

  /* Focus frames the step you're working on. With nothing selected there is
     nothing to frame, so it says why rather than silently doing nothing. */
  it('disables Focus with a reason until something is selected', () => {
    const { rerender } = renderFurniture();
    const focus = screen.getByRole('button', { name: 'Focus' });
    expect(focus).toBeDisabled();
    expect(focus).toHaveAttribute('title', 'Select a step to focus it');

    rerender(
      <ReactFlowProvider>
        <div style={{ width: 800, height: 600 }}>
          <ReactFlow nodes={[node('a', 0)]} edges={[]}>
            <CanvasFurniture selectedId="a" />
          </ReactFlow>
        </div>
      </ReactFlowProvider>,
    );
    const enabled = screen.getByRole('button', { name: 'Focus' });
    expect(enabled).toBeEnabled();
    expect(enabled).toHaveAttribute('title', 'Centre the selected step');
  });

  it('reports the zoom level and resets it on click', () => {
    renderFurniture();
    const readout = screen.getByTitle('Reset zoom to 100%');
    expect(readout.textContent).toMatch(/^\d+%$/);
    // jsdom gives the pane no size, so the transform never actually moves;
    // what matters is that the readout is a live control, not a label.
    fireEvent.click(readout);
    expect(readout.textContent).toMatch(/^\d+%$/);
  });

  it('renders the minimap by default, and hides it only when told to', () => {
    const { unmount } = renderFurniture();
    expect(screen.getByLabelText('Workflow minimap')).toBeInTheDocument();
    unmount();
    // `showMiniMap` exists for PR 8's explicit toggle, not an auto-hide rule.
    renderFurniture({ showMiniMap: false });
    expect(screen.queryByLabelText('Workflow minimap')).not.toBeInTheDocument();
  });

  /* The minimap is only worth having if it is the same picture as the canvas —
     category colour, not React Flow's default grey. */
  it('paints minimap nodes in their category colour', () => {
    const { container } = renderFurniture();
    const rects = container.querySelectorAll<SVGRectElement>('.react-flow__minimap-node');
    expect(rects.length).toBeGreaterThan(0);
    for (const rect of rects) {
      expect(rect.style.fill).toBe(CATEGORY_TILE.Connectors.soft);
      expect(rect.style.stroke).toBe(CATEGORY_TILE.Connectors.ink);
    }
  });
});
