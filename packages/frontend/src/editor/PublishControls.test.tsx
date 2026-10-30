import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { diffDefinitions, type FlowGraph } from './diff';
import {
  draftChangeCount,
  PublishControls,
  publishStateChip,
  type PublishControlsProps,
} from './PublishControls';


function mount(overrides: Partial<PublishControlsProps> = {}) {
  const props: PublishControlsProps = {
    publishedVersion: 0,
    isActive: false,
    publishPending: false,
    togglePending: false,
    onPublish: vi.fn(),
    onToggleActive: vi.fn(),
    ...overrides,
  };
  render(<PublishControls {...props} />);
  return props;
}

/** T4.2: Active and Version history moved behind the cluster's ▾ half, so a
 *  test that wants them has to open it the way a user does. */
function openMenu() {
  // Radix opens a DropdownMenu on pointerdown, not click — the same helper the
  // page tests use (`FlowsPage.test.tsx`).
  fireEvent.pointerDown(screen.getByRole('button', { name: /Open publish options/ }), {
    button: 0,
    pointerType: 'mouse',
  });
}

describe('PublishControls', () => {
  it('shows Draft and keeps the Active toggle disabled before the first publish', () => {
    mount();
    // The state is on the trigger itself, readable without opening anything.
    expect(
      screen.getByRole('button', { name: /Workflow state: Draft · not published/ }),
    ).toBeInTheDocument();
    openMenu();
    expect(screen.getByRole('switch', { name: 'Active' })).toBeDisabled();
  });

  it('shows the published version and enables the toggle after publish', () => {
    mount({ publishedVersion: 3 });
    expect(screen.getByRole('button', { name: /Workflow state: Draft · v3 live/ })).toBeInTheDocument();
    openMenu();
    expect(screen.getByRole('switch', { name: 'Active' })).toBeEnabled();
  });

  it('counts the draft’s changes against the live version on the trigger (A1)', () => {
    mount({ publishedVersion: 2, changeCount: 3 });
    const trigger = screen.getByRole('button', {
      name: /Workflow state: Draft · 3 changes · v2 live/,
    });
    // Toolbar diet: the bar shows the count as a badge; the live version is
    // in the accessible name and the tooltip, not on the bar.
    expect(within(trigger).getByTestId('publish-change-count')).toHaveTextContent('3');
    expect(trigger).not.toHaveTextContent('v2 live');
  });

  it('publishes on click', () => {
    const props = mount();
    fireEvent.click(screen.getByRole('button', { name: 'Publish' }));
    expect(props.onPublish).toHaveBeenCalledTimes(1);
  });

  it('toggles activation with the next state', () => {
    const props = mount({ publishedVersion: 1, isActive: false });
    openMenu();
    fireEvent.click(screen.getByRole('switch', { name: 'Active' }));
    expect(props.onToggleActive).toHaveBeenCalledWith(true);
  });

  it('reflects the active state on the switch', () => {
    mount({ publishedVersion: 1, isActive: true });
    openMenu();
    expect(screen.getByRole('switch', { name: 'Active' })).toBeChecked();
  });

  it('marks an active workflow on the trigger, so "is this live?" needs no click', () => {
    mount({ publishedVersion: 1, isActive: true });
    expect(screen.getByRole('img', { name: 'Active' })).toBeInTheDocument();
  });

  it('shows a running-gate chip and disables Publish + Active while gating', () => {
    mount({ publishedVersion: 1, isActive: false, publishStatus: 'pending_gate' });
    expect(
      screen.getByRole('button', { name: /Workflow state: Gate running…/ }),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Gating…' })).toBeDisabled();
    openMenu();
    expect(screen.getByRole('switch', { name: 'Active' })).toBeDisabled();
  });

  it('shows a blocked chip when the last publish failed its gate', () => {
    mount({ publishedVersion: 0, publishStatus: 'blocked' });
    expect(
      screen.getByRole('button', { name: /Workflow state: Gate blocked/ }),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Publish' })).toBeEnabled();
  });

  it('offers version history from the cluster when the caller has a dialog', () => {
    const onOpenHistory = vi.fn();
    mount({ onOpenHistory });
    openMenu();
    fireEvent.click(screen.getByRole('menuitem', { name: 'Version history…' }));
    expect(onOpenHistory).toHaveBeenCalledTimes(1);
  });

  it('offers Discard draft once published and the draft has changes (B3)', () => {
    const onDiscardDraft = vi.fn();
    mount({ publishedVersion: 2, changeCount: 1, onDiscardDraft });
    openMenu();
    fireEvent.click(screen.getByRole('menuitem', { name: 'Discard draft (reset to v2)…' }));
    expect(onDiscardDraft).toHaveBeenCalledTimes(1);
  });

  it('offers no Discard draft with nothing to discard, or nothing to reset to', () => {
    const onDiscardDraft = vi.fn();
    const { unmount } = render(
      <PublishControls
        publishedVersion={2}
        isActive={false}
        publishPending={false}
        togglePending={false}
        onPublish={vi.fn()}
        onToggleActive={vi.fn()}
        changeCount={0}
        onDiscardDraft={onDiscardDraft}
      />,
    );
    openMenu();
    expect(screen.queryByRole('menuitem', { name: /Discard draft/ })).toBeNull();
    unmount();

    mount({ publishedVersion: 0, onDiscardDraft });
    openMenu();
    expect(screen.queryByRole('menuitem', { name: /Discard draft/ })).toBeNull();
  });

  it('omits version history for a caller that has none', () => {
    mount();
    openMenu();
    expect(screen.queryByRole('menuitem', { name: 'Version history…' })).not.toBeInTheDocument();
  });
});

describe('publishStateChip', () => {
  it('prefers gate state over the published version', () => {
    expect(publishStateChip(4, 'pending_gate').text).toBe('Gate running…');
    expect(publishStateChip(4, 'blocked').text).toBe('Gate blocked');
  });

  it('names the draft first and the live version second', () => {
    expect(publishStateChip(4, 'idle').text).toBe('Draft · v4 live');
    expect(publishStateChip(4, 'idle', 0).text).toBe('v4 live · no changes');
    expect(publishStateChip(4, 'idle', 1).text).toBe('Draft · 1 change · v4 live');
    expect(publishStateChip(4, 'idle', 5).text).toBe('Draft · 5 changes · v4 live');
    expect(publishStateChip(0, 'idle').text).toBe('Draft · not published');
  });

  it('keeps the gate states ahead of the change count', () => {
    expect(publishStateChip(4, 'pending_gate', 3).text).toBe('Gate running…');
    expect(publishStateChip(4, 'blocked', 3).text).toBe('Gate blocked');
  });
});

describe('draftChangeCount', () => {
  const live: FlowGraph = {
    nodes: [
      { id: 'start', type: 'tamtree.manual_trigger', params: {} },
      { id: 'greet', type: 'tamtree.set', params: { fields: { greeting: 'hello' } } },
      { id: 'bye', type: 'tamtree.set', params: {} },
    ],
    connections: [
      { from_node: 'start', from_port: 'main', to_node: 'greet', to_port: 'main' },
      { from_node: 'greet', from_port: 'main', to_node: 'bye', to_port: 'main' },
    ],
  } as FlowGraph;

  it('is zero for an untouched draft', () => {
    expect(draftChangeCount(diffDefinitions(live, live))).toBe(0);
  });

  it('counts changed steps plus changed connections', () => {
    const draft = {
      // `greet` edited, `bye` removed, `shout` added …
      nodes: [
        live.nodes[0],
        { ...live.nodes[1], params: { fields: { greeting: 'hi' } } },
        { id: 'shout', type: 'tamtree.set', params: {} },
      ],
      // … one connection gone with `bye`, one added to `shout`.
      connections: [
        live.connections[0],
        { from_node: 'greet', from_port: 'main', to_node: 'shout', to_port: 'main' },
      ],
    } as FlowGraph;
    expect(draftChangeCount(diffDefinitions(live, draft))).toBe(5);
  });
});
