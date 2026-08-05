import { fireEvent, render, screen, within } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { NodePickerPopover } from './NodePickerPopover';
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
    manifest('tamtree.extract', 'Extract', 'AI'),
    manifest('tamtree.set', 'Set Fields', 'Data'),
    manifest('tamtree.sort', 'Sort', 'Data'),
    manifest('tamtree.respond_to_webhook', 'Respond to Webhook', 'Flow'),
  ].map((m) => [m.name, m]),
);

function renderPicker(props: Partial<Parameters<typeof NodePickerPopover>[0]> = {}) {
  const onPick = vi.fn();
  const onClose = vi.fn();
  const result = render(
    <NodePickerPopover
      open
      onClose={onClose}
      manifests={MANIFESTS}
      onPick={onPick}
      {...props}
    />,
  );
  return { ...result, onPick, onClose };
}

const dialog = () => screen.getByRole('dialog');
const categoryRow = (name: string) =>
  within(screen.getByRole('navigation', { name: 'Categories' })).getByRole('button', {
    name: new RegExp(`^${name}`),
  });

describe('NodePickerPopover', () => {
  it('renders nothing until it is opened', () => {
    render(
      <NodePickerPopover open={false} onClose={vi.fn()} manifests={MANIFESTS} onPick={vi.fn()} />,
    );
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('offers everything, grouped, with the search focused', () => {
    renderPicker();
    expect(within(dialog()).getByRole('button', { name: /Set Fields/ })).toBeInTheDocument();
    // The grid is grouped: a category appears both as a rail row and as a
    // group header, so this asks for the heading specifically.
    expect(within(dialog()).getByRole('heading', { name: 'Triggers' })).toBeInTheDocument();
    // You open this to type, so typing must work without a click first.
    expect(document.activeElement).toBe(screen.getByLabelText('Search all steps'));
  });

  it('never offers an excluded type', () => {
    renderPicker({ excludeTypes: new Set(['tamtree.agent_step']) });
    expect(within(dialog()).queryByRole('button', { name: /Agent step/ })).toBeNull();
  });

  describe('the category rail', () => {
    it('filters the grid and drops the now-redundant group header', () => {
      renderPicker();
      fireEvent.click(categoryRow('Data'));
      expect(within(dialog()).getByRole('button', { name: /Set Fields/ })).toBeInTheDocument();
      expect(within(dialog()).queryByRole('button', { name: /Classify/ })).toBeNull();
      // The rail already says which category — repeating it is chrome.
      expect(within(dialog()).queryByRole('heading', { name: 'Data' })).toBeNull();
    });

    /* Counts answer "where are my matches", which is only useful *before* you
       pick a category — filtering them by the current pick makes every other
       row read zero. */
    it('counts against the search but ignores the active category', () => {
      renderPicker();
      fireEvent.click(categoryRow('Data'));
      expect(categoryRow('AI').textContent).toContain('3');
      fireEvent.change(screen.getByLabelText('Search all steps'), { target: { value: 'ex' } });
      // "Extract" only; the AI row updates, and Data drops away entirely.
      expect(categoryRow('AI').textContent).toContain('1');
    });

    it('falls back to All when the active category stops matching', () => {
      renderPicker();
      fireEvent.click(categoryRow('Data'));
      fireEvent.change(screen.getByLabelText('Search all steps'), { target: { value: 'classify' } });
      expect(categoryRow('All steps')).toHaveAttribute('aria-pressed', 'true');
    });
  });

  describe('keyboard navigation', () => {
    it('walks the grid four at a time on the vertical axis', () => {
      const { onPick } = renderPicker();
      const grid = dialog();
      // The first entry starts selected.
      fireEvent.keyDown(grid, { key: 'ArrowRight' });
      fireEvent.keyDown(grid, { key: 'ArrowDown' }); // +4 → index 5
      fireEvent.keyDown(grid, { key: 'ArrowLeft' }); // → index 4
      fireEvent.keyDown(grid, { key: 'Enter' });
      // Render order is category order then display name: Manual Trigger,
      // Webhook Trigger | Agent step, Classify, Extract | Set Fields, Sort |
      // Respond to Webhook. Right (1) then down (+4 → 5) then left (4).
      expect(onPick).toHaveBeenCalledWith(MANIFESTS.get('tamtree.extract'));
    });

    it('never runs off either end of the grid', () => {
      const { onPick } = renderPicker();
      const grid = dialog();
      for (let i = 0; i < 20; i++) fireEvent.keyDown(grid, { key: 'ArrowUp' });
      fireEvent.keyDown(grid, { key: 'Enter' });
      expect(onPick).toHaveBeenCalledTimes(1);
      expect(onPick.mock.calls[0][0].display_name).toBe('Manual Trigger');
    });

    it('resets the cursor when the visible set changes under it', () => {
      // Otherwise Enter fires on a step that scrolled out of existence two
      // keystrokes ago.
      const { onPick } = renderPicker();
      fireEvent.keyDown(dialog(), { key: 'ArrowDown' });
      fireEvent.change(screen.getByLabelText('Search all steps'), { target: { value: 'sort' } });
      fireEvent.keyDown(dialog(), { key: 'Enter' });
      expect(onPick).toHaveBeenCalledWith(MANIFESTS.get('tamtree.sort'));
    });
  });

  describe('insert eligibility', () => {
    const noTriggers = (m: NodeManifest) =>
      m.kind === 'trigger' ? 'a trigger can only start a flow' : null;

    /* Disabled with a reason, never hidden: "why can't I put a trigger here?"
       has to have an answer on screen, and a silently shorter list makes the
       user doubt the search instead. */
    it('shows ineligible steps disabled, with the reason', () => {
      renderPicker({ eligibility: noTriggers });
      const trigger = within(dialog()).getByRole('button', { name: /Manual Trigger/ });
      expect(trigger).toBeDisabled();
      expect(trigger).toHaveAttribute('title', 'a trigger can only start a flow');
      expect(within(trigger).getByText('a trigger can only start a flow')).toBeInTheDocument();
    });

    it('refuses to add one, by click or by Enter', () => {
      const { onPick, onClose } = renderPicker({ eligibility: noTriggers });
      fireEvent.click(within(dialog()).getByRole('button', { name: /Manual Trigger/ }));
      fireEvent.keyDown(dialog(), { key: 'Enter' }); // cursor starts on it
      expect(onPick).not.toHaveBeenCalled();
      expect(onClose).not.toHaveBeenCalled();
    });

    it('leaves eligible steps alone', () => {
      const { onPick } = renderPicker({ eligibility: noTriggers });
      fireEvent.click(within(dialog()).getByRole('button', { name: /Classify/ }));
      expect(onPick).toHaveBeenCalledWith(MANIFESTS.get('tamtree.classify'));
    });
  });

  it('adds on click and closes', () => {
    const { onPick, onClose } = renderPicker();
    fireEvent.click(within(dialog()).getByRole('button', { name: /Set Fields/ }));
    expect(onPick).toHaveBeenCalledWith(MANIFESTS.get('tamtree.set'));
    expect(onClose).toHaveBeenCalled();
  });

  it('carries the manifest name on a drag out', () => {
    renderPicker();
    const setData = vi.fn();
    fireEvent.dragStart(within(dialog()).getByRole('button', { name: /Classify/ }), {
      dataTransfer: { setData, effectAllowed: '' },
    });
    expect(setData).toHaveBeenCalledWith('application/tamtree-node', 'tamtree.classify');
  });

  it('says so when nothing matches', () => {
    renderPicker();
    fireEvent.change(screen.getByLabelText('Search all steps'), { target: { value: 'zzzz' } });
    expect(within(dialog()).getByText(/Nothing matches/)).toBeInTheDocument();
  });

  it('takes a caller-supplied title for insert mode', () => {
    renderPicker({ title: 'Insert a step between start and finish' });
    expect(
      screen.getByRole('dialog', { name: 'Insert a step between start and finish' }),
    ).toBeInTheDocument();
    // The search keeps its own name — the dialog is what the title describes.
    expect(screen.getByLabelText('Search all steps')).toBeInTheDocument();
  });
});
