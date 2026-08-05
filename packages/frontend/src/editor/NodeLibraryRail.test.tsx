import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { NodeLibraryRail } from './NodeLibraryRail';
import type { NodeManifest } from './types';

function manifest(
  name: string,
  display_name: string,
  category: string,
  kind: NodeManifest['kind'] = 'action',
): NodeManifest {
  return {
    name,
    display_name,
    description: `${display_name} does a thing.`,
    category,
    kind,
    inputs: [{ name: 'main', type: 'main', required: false }],
    outputs: [{ name: 'main', type: 'main', required: false }],
    params: [],
  };
}

const MANIFESTS = new Map(
  [
    manifest('tamtree.manual_trigger', 'Manual Trigger', 'Triggers', 'trigger'),
    manifest('tamtree.webhook_trigger', 'Webhook Trigger', 'Triggers', 'trigger'),
    manifest('tamtree.agent_step', 'Agent step', 'AI', 'ai_root'),
    manifest('tamtree.classify', 'Classify', 'AI'),
    manifest('tamtree.retrieve', 'Search Knowledge', 'Knowledge'),
    manifest('tamtree.approval', 'Approval', 'Human'),
    manifest('tamtree.set', 'Set Fields', 'Data'),
    manifest('tamtree.agent', 'Agent', 'AI', 'ai_root'),
  ].map((m) => [m.name, m]),
);

function renderRail(props: Partial<Parameters<typeof NodeLibraryRail>[0]> = {}) {
  const onAdd = vi.fn();
  const result = render(<NodeLibraryRail manifests={MANIFESTS} onAdd={onAdd} {...props} />);
  return { ...result, onAdd };
}

const tabs = () => screen.getAllByRole('tab');
const tabNamed = (name: string) => tabs().find((tab) => tab.textContent?.startsWith(name))!;

describe('NodeLibraryRail', () => {
  it('offers every registered step, grouped by category', () => {
    renderRail();
    expect(screen.getByRole('button', { name: /Manual Trigger/ })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Set Fields/ })).toBeInTheDocument();
    // The catalogue is the manifests — there is nothing here that isn't real.
    expect(tabNamed('All').textContent).toContain(String(MANIFESTS.size));
  });

  it('never offers an excluded type', () => {
    // The crew lead runs only inside a crew; offering it in a pipeline used to
    // produce a node that published fine and then died at run time.
    renderRail({ excludeTypes: new Set(['tamtree.agent']) });
    expect(screen.queryByRole('button', { name: /^Agent$/ })).toBeNull();
    expect(tabNamed('All').textContent).toContain(String(MANIFESTS.size - 1));
  });

  it('filters the strip to one category', () => {
    renderRail();
    fireEvent.click(tabNamed('Triggers'));
    expect(screen.getByRole('button', { name: /Manual Trigger/ })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Set Fields/ })).toBeNull();
  });

  /* The counts have to answer "where are my matches", which means they ignore
     the *category* filter while respecting the search. */
  it('keeps tab counts live against the search and blind to the active tab', () => {
    renderRail();
    fireEvent.click(tabNamed('Triggers'));
    fireEvent.change(screen.getByLabelText('Search steps'), { target: { value: 'agent' } });
    // Still shows how many AI matches exist, even though Triggers is active.
    expect(tabNamed('AI')).toBeDefined();
    expect(tabNamed('All').textContent).toContain('2');
  });

  /* A tab can vanish under you — type a query the active category no longer
     matches and the strip would render nothing, with no way back. */
  it('falls back to All when the active category stops matching', () => {
    renderRail();
    fireEvent.click(tabNamed('Data'));
    fireEvent.change(screen.getByLabelText('Search steps'), { target: { value: 'agent' } });
    expect(tabNamed('All').getAttribute('aria-selected')).toBe('true');
  });

  it('recovers from an empty search', () => {
    renderRail();
    const search = screen.getByLabelText('Search steps');
    fireEvent.change(search, { target: { value: 'zzzzz' } });
    expect(screen.getByText(/No steps match/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Clear the search' }));
    expect(screen.getByRole('button', { name: /Set Fields/ })).toBeInTheDocument();
  });

  describe('the Agentic AI collection', () => {
    it('leads the All tab and marks its members wherever they appear', () => {
      const { container } = renderRail();
      expect(tabNamed('✦ Agentic AI')).toBeDefined();
      const agenticTile = screen.getByRole('button', { name: /Agent step/ });
      expect(within(agenticTile).getByText('✦')).toBeInTheDocument();
      // A non-member carries no mark.
      const plain = screen.getByRole('button', { name: /Set Fields/ });
      expect(within(plain).queryByText('✦')).toBeNull();
      expect(container).toBeTruthy();
    });

    it('groups into chapters under its own tab', () => {
      renderRail();
      fireEvent.click(tabNamed('✦ Agentic AI'));
      expect(screen.getByText('Agents')).toBeInTheDocument();
      expect(screen.getByText('Grounding')).toBeInTheDocument();
      expect(screen.getByText('Safety & people')).toBeInTheDocument();
      // And only members are in it.
      expect(screen.queryByRole('button', { name: /Set Fields/ })).toBeNull();
    });
  });

  it('adds a step on click', () => {
    const { onAdd } = renderRail();
    fireEvent.click(screen.getByRole('button', { name: /Classify/ }));
    expect(onAdd).toHaveBeenCalledWith(MANIFESTS.get('tamtree.classify'));
  });

  it('carries the manifest name on a drag', () => {
    renderRail();
    const setData = vi.fn();
    fireEvent.dragStart(screen.getByRole('button', { name: /Classify/ }), {
      dataTransfer: { setData, effectAllowed: '' },
    });
    expect(setData).toHaveBeenCalledWith('application/tamtree-node', 'tamtree.classify');
  });

  /* A click on a tab re-renders the tab row and detaches the clicked button.
     An outside-click handler walking up from `event.target` then finds nothing
     above it and treats the click as a canvas click, silently dropping the
     canvas selection. */
  it('stops tab clicks from escaping to the canvas', () => {
    const onOutside = vi.fn();
    render(
      <div onClick={onOutside}>
        <NodeLibraryRail manifests={MANIFESTS} onAdd={vi.fn()} />
      </div>,
    );
    fireEvent.click(tabNamed('Triggers'));
    expect(onOutside).not.toHaveBeenCalled();
  });

  it('shows the More tile only when there is somewhere for it to go', () => {
    const { unmount } = renderRail();
    expect(screen.queryByRole('button', { name: /More/ })).toBeNull();
    unmount();
    const onBrowseAll = vi.fn();
    renderRail({ onBrowseAll });
    fireEvent.click(screen.getByRole('button', { name: /More/ }));
    expect(onBrowseAll).toHaveBeenCalled();
  });

  /* `max-height: 0` zeroes an element's height but not its width or its
     focusability — a collapsed rail whose body was only clipped would still
     hand tab focus to controls nobody can see. */
  it('collapses to a slim strip and takes its body out of the DOM flow', () => {
    renderRail();
    const toggle = screen.getByRole('button', { name: /Node library/ });
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryAllByRole('tab')).toHaveLength(0);
    fireEvent.click(toggle);
    expect(screen.getAllByRole('tab').length).toBeGreaterThan(0);
  });

  it('reads a hovered step’s own description into the header', () => {
    renderRail();
    fireEvent.mouseEnter(screen.getByRole('button', { name: /Classify/ }));
    expect(screen.getByText('Classify does a thing.')).toBeInTheDocument();
  });
});
