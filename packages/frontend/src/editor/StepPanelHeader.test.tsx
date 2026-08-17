import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { StepPanelHeader } from './StepPanelHeader';
import { tileFor, tileWash } from './tiles';
import type { NodeManifest } from './types';

function manifest(overrides: Partial<NodeManifest> & { name: string }): NodeManifest {
  return {
    display_name: overrides.name,
    description: '',
    category: 'Logic',
    kind: 'action',
    inputs: [],
    outputs: [],
    params: [],
    ...overrides,
  };
}

function mount(category: string) {
  const node = manifest({ name: 'tamtree.set', display_name: 'Set Fields', category });
  render(
    <StepPanelHeader
      tile={tileFor(node)}
      manifest={node}
      instanceId="odd"
      nodeIds={['odd']}
    />,
  );
  return { node, band: screen.getByRole('banner') };
}

describe('StepPanelHeader', () => {
  /* The identity band is the colour of the tile you just clicked — the whole
     point of a category colour is that the canvas and the panel are one
     picture. It used to read `Tile.soft`, which W2.6 left on the `--identity-*`
     ramp while `ink` moved to `--node-*`: a Logic step was an indigo tile with
     a *pink* header, and Data's header was plain white. */
  it('washes the band with the same hue as the node’s tile', () => {
    const { band } = mount('Logic');
    expect(band.style.background).toBe(tileWash('var(--node-logic)'));
    // The wash meets the body's white below it, so it needs an edge of its own.
    expect(band.style.borderBottomColor).toContain('var(--node-logic)');
  });

  it('gives a plugin category the wash of the kind it fell back to', () => {
    const { node, band } = mount('Acme CRM');
    // Not a `CATEGORY_TILE` entry, so `tileFor` degrades to the kind — and the
    // band applies the construction rule to whatever ink it got, which is what
    // keeps it matching the canvas tile for plugin nodes too.
    expect(band.style.background).toBe(tileWash(tileFor(node).ink));
  });
});
