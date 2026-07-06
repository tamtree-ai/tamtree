import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { groupByCategory, NodePalette } from './NodePalette';
import type { NodeManifest } from './types';

function manifest(overrides: Partial<NodeManifest> & { name: string }): NodeManifest {
  return {
    display_name: overrides.name,
    description: '',
    category: 'Core',
    kind: 'action',
    inputs: [],
    outputs: [],
    params: [],
    ...overrides,
  };
}

const CATALOG = [
  manifest({ name: 'tamtree.http_request', display_name: 'HTTP Request', category: 'Apps' }),
  manifest({ name: 'tamtree.if', display_name: 'If', category: 'Logic' }),
  manifest({ name: 'tamtree.wait', display_name: 'Wait', category: 'Logic' }),
  manifest({
    name: 'tamtree.manual_trigger',
    display_name: 'Manual Trigger',
    category: 'Core',
    kind: 'trigger',
    description: 'Start the flow by hand',
  }),
];
const MANIFESTS = new Map(CATALOG.map((entry) => [entry.name, entry]));

describe('groupByCategory', () => {
  it('groups sorted categories with sorted items', () => {
    const groups = groupByCategory(CATALOG);
    expect(groups.map(([category]) => category)).toEqual(['Apps', 'Core', 'Logic']);
    expect(groups[2][1].map((entry) => entry.display_name)).toEqual(['If', 'Wait']);
  });

  it('filters case-insensitively across name, display name, and description', () => {
    expect(groupByCategory(CATALOG, 'HTTP')).toHaveLength(1);
    expect(groupByCategory(CATALOG, 'tamtree.wait')[0][1][0].display_name).toBe('Wait');
    expect(groupByCategory(CATALOG, 'by hand')[0][1][0].display_name).toBe('Manual Trigger');
    expect(groupByCategory(CATALOG, 'no-such-step')).toHaveLength(0);
  });
});

describe('NodePalette', () => {
  it('renders every category group and step', () => {
    render(<NodePalette manifests={MANIFESTS} onAdd={() => {}} />);
    for (const label of ['Apps', 'Core', 'Logic']) {
      expect(screen.getByText(label)).toBeInTheDocument();
    }
    for (const step of ['HTTP Request', 'If', 'Wait', 'Manual Trigger']) {
      expect(screen.getByRole('button', { name: step })).toBeInTheDocument();
    }
  });

  it('narrows the list from the search box and shows an empty state', () => {
    render(<NodePalette manifests={MANIFESTS} onAdd={() => {}} />);
    const search = screen.getByLabelText('Search steps');

    fireEvent.change(search, { target: { value: 'if' } });
    expect(screen.getByRole('button', { name: 'If' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Wait' })).not.toBeInTheDocument();
    expect(screen.queryByText('Apps')).not.toBeInTheDocument();

    fireEvent.change(search, { target: { value: 'zzz' } });
    expect(screen.getByText(/No steps match/)).toBeInTheDocument();
  });

  it('adds on click', () => {
    const onAdd = vi.fn();
    render(<NodePalette manifests={MANIFESTS} onAdd={onAdd} />);
    fireEvent.click(screen.getByRole('button', { name: 'If' }));
    expect(onAdd).toHaveBeenCalledWith(MANIFESTS.get('tamtree.if'));
  });

  it('marks drags with the palette payload', () => {
    render(<NodePalette manifests={MANIFESTS} onAdd={() => {}} />);
    const setData = vi.fn();
    fireEvent.dragStart(screen.getByRole('button', { name: 'If' }), {
      dataTransfer: { setData, effectAllowed: '' },
    });
    expect(setData).toHaveBeenCalledWith('application/tamtree-node', 'tamtree.if');
  });
});
