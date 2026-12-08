import { fireEvent, render, screen, within } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { AddStepDialog } from './AddStepDialog';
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

function renderDialog(props: Partial<Parameters<typeof AddStepDialog>[0]> = {}) {
  const onPick = vi.fn();
  const onClose = vi.fn();
  const result = render(
    <AddStepDialog open onClose={onClose} manifests={MANIFESTS} onPick={onPick} {...props} />,
  );
  return { ...result, onPick, onClose };
}

const dialog = () => screen.getByRole('dialog');
const categoryRow = (name: string) =>
  within(screen.getByRole('navigation', { name: 'Categories' })).getByRole('button', {
    name: new RegExp(`^${name}`),
  });
/** A step card in the grid, not its category row of the same name. */
const card = (name: RegExp) =>
  within(dialog())
    .getAllByRole('button', { name })
    .filter((button) => button.closest('nav') === null);

beforeEach(() => {
  localStorage.clear();
});

describe('AddStepDialog', () => {
  it('renders nothing until it is opened', () => {
    render(
      <AddStepDialog open={false} onClose={vi.fn()} manifests={MANIFESTS} onPick={vi.fn()} />,
    );
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('offers everything, grouped, with the search focused', () => {
    renderDialog();
    expect(card(/Set Fields/)).toHaveLength(1);
    // The grid is grouped: a category appears both as a panel row and as a
    // group header, so this asks for the heading specifically.
    expect(within(dialog()).getByRole('heading', { name: 'Triggers' })).toBeInTheDocument();
    // You open this to type, so typing must work without a click first.
    expect(document.activeElement).toBe(screen.getByLabelText('Search all steps'));
  });

  it('describes each step, not just names it', () => {
    // With the rail gone this is the only place the catalogue is described, and
    // "HTTP Request" alone is not enough to choose by.
    renderDialog();
    expect(within(card(/Set Fields/)[0]).getByText('Set Fields does a thing.')).toBeInTheDocument();
  });

  /* The palette matched a step by its *type name* and its description as well
     as its display name, and that is how you find "Respond to Webhook" by
     typing "webhook". The canvas rework deleted the palette and the search moved into the
     picker shell; this is the coverage following it. */
  it('finds a step by its type name and by its description, not just its title', () => {
    renderDialog();
    const search = screen.getByLabelText('Search all steps');

    fireEvent.change(search, { target: { value: 'tamtree.sort' } });
    expect(card(/Sort/)).toHaveLength(1);
    expect(within(dialog()).queryByRole('button', { name: /Classify/ })).toBeNull();

    fireEvent.change(search, { target: { value: 'Extract does' } });
    expect(card(/Extract/)).toHaveLength(1);

    fireEvent.change(search, { target: { value: 'no-such-step' } });
    expect(within(dialog()).getByText(/Nothing matches/)).toBeInTheDocument();
  });

  it('finds the Records steps by "spreadsheet", which neither their names nor descriptions say', () => {
    const manifests = new Map(MANIFESTS);
    const take = manifest('tamtree.records_claim', 'Take next record', 'Data');
    manifests.set(take.name, take);
    renderDialog({ manifests });

    fireEvent.change(screen.getByLabelText('Search all steps'), {
      target: { value: 'spreadsheet' },
    });
    expect(card(/Take next record/)).toHaveLength(1);
  });

  it('never offers an excluded type', () => {
    renderDialog({ excludeTypes: new Set(['tamtree.agent_step']) });
    expect(within(dialog()).queryByRole('button', { name: /Agent step/ })).toBeNull();
  });

  describe('the category panel', () => {
    it('filters the grid and drops the now-redundant group header', () => {
      renderDialog();
      fireEvent.click(categoryRow('Data'));
      expect(card(/Set Fields/)).toHaveLength(1);
      expect(within(dialog()).queryByRole('button', { name: /Classify/ })).toBeNull();
      // The panel already says which category — repeating it is chrome.
      expect(within(dialog()).queryByRole('heading', { name: 'Data' })).toBeNull();
    });

    /* Counts answer "where are my matches", which is only useful *before* you
       pick a category — filtering them by the current pick makes every other
       row read zero. */
    it('counts against the search but ignores the active category', () => {
      renderDialog();
      fireEvent.click(categoryRow('Data'));
      expect(categoryRow('AI').textContent).toContain('3');
      fireEvent.change(screen.getByLabelText('Search all steps'), { target: { value: 'ex' } });
      // "Extract" only; the AI row updates, and Data drops away entirely.
      expect(categoryRow('AI').textContent).toContain('1');
    });

    it('falls back to All when the active category stops matching', () => {
      renderDialog();
      fireEvent.click(categoryRow('Data'));
      fireEvent.change(screen.getByLabelText('Search all steps'), {
        target: { value: 'classify' },
      });
      expect(categoryRow('All steps')).toHaveAttribute('aria-pressed', 'true');
    });

    it('offers the curated agentic collection as a row of its own', () => {
      // It is a collection, not a category: its members keep their real
      // categories, and the row exists because the agent story spans four of
      // them and no single category can tell it.
      renderDialog();
      fireEvent.click(categoryRow('Agentic AI'));
      expect(card(/Agent step/)).toHaveLength(1);
      expect(card(/Classify/)).toHaveLength(1);
      // "Set Fields" is not part of the agent story.
      expect(within(dialog()).queryByRole('button', { name: /Set Fields/ })).toBeNull();
    });
  });

  describe('recently used', () => {
    it('leads "All" with your last picks once you have made some', () => {
      const first = renderDialog();
      fireEvent.click(card(/Sort/)[0]);
      expect(first.onPick).toHaveBeenCalledWith(MANIFESTS.get('tamtree.sort'));
      first.unmount();

      renderDialog();
      expect(within(dialog()).getByRole('heading', { name: 'Recently used' })).toBeInTheDocument();
      // Listed twice on purpose: in the row and in its own category.
      expect(card(/Sort/)).toHaveLength(2);
    });

    it('stands aside as soon as you start typing', () => {
      // Once you are searching you want the matches, not your habits.
      const first = renderDialog();
      fireEvent.click(card(/Sort/)[0]);
      first.unmount();

      renderDialog();
      fireEvent.change(screen.getByLabelText('Search all steps'), { target: { value: 'sort' } });
      expect(within(dialog()).queryByRole('heading', { name: 'Recently used' })).toBeNull();
      expect(card(/Sort/)).toHaveLength(1);
    });

    it('drops a remembered step whose type no longer exists', () => {
      // A plugin uninstalled since the pick was recorded. A shorter row, never
      // a hole — which is why names are resolved at render, not stored.
      localStorage.setItem(
        'tamtree.editor.recent-steps',
        JSON.stringify(['tamtree.gone', 'tamtree.sort']),
      );
      renderDialog();
      const recentSection = within(dialog())
        .getByRole('heading', { name: 'Recently used' })
        .parentElement!;
      expect(within(recentSection).getAllByRole('button')).toHaveLength(1);
    });
  });

  describe('keyboard navigation', () => {
    it('walks the list one at a time', () => {
      // A card grid that reflows with the width has no fixed column count, so
      // "down" cannot be a reliable +N — the list is walked linearly instead.
      const { onPick } = renderDialog();
      fireEvent.keyDown(dialog(), { key: 'ArrowDown' });
      fireEvent.keyDown(dialog(), { key: 'ArrowDown' });
      fireEvent.keyDown(dialog(), { key: 'Enter' });
      // Render order is category order then display name: Manual Trigger,
      // Webhook Trigger | Agent step, Classify, Extract | …
      expect(onPick).toHaveBeenCalledWith(MANIFESTS.get('tamtree.agent_step'));
    });

    it('never runs off either end of the list', () => {
      const { onPick } = renderDialog();
      for (let i = 0; i < 20; i++) fireEvent.keyDown(dialog(), { key: 'ArrowUp' });
      fireEvent.keyDown(dialog(), { key: 'Enter' });
      expect(onPick).toHaveBeenCalledTimes(1);
      expect(onPick.mock.calls[0][0].display_name).toBe('Manual Trigger');
    });

    it('resets the cursor when the visible set changes under it', () => {
      // Otherwise Enter fires on a step that scrolled out of existence two
      // keystrokes ago.
      const { onPick } = renderDialog();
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
    it('shows ineligible steps disabled, with the reason in place of the description', () => {
      renderDialog({ eligibility: noTriggers });
      const trigger = card(/Manual Trigger/)[0];
      expect(trigger).toBeDisabled();
      expect(trigger).toHaveAttribute('title', 'a trigger can only start a flow');
      expect(within(trigger).getByText('a trigger can only start a flow')).toBeInTheDocument();
    });

    it('refuses to add one, by click or by Enter', () => {
      const { onPick, onClose } = renderDialog({ eligibility: noTriggers });
      fireEvent.click(card(/Manual Trigger/)[0]);
      fireEvent.keyDown(dialog(), { key: 'Enter' }); // cursor starts on it
      expect(onPick).not.toHaveBeenCalled();
      expect(onClose).not.toHaveBeenCalled();
    });

    it('does not record a refused step as recently used', () => {
      const { unmount } = renderDialog({ eligibility: noTriggers });
      fireEvent.click(card(/Manual Trigger/)[0]);
      unmount();
      renderDialog();
      expect(within(dialog()).queryByRole('heading', { name: 'Recently used' })).toBeNull();
    });

    it('leaves eligible steps alone', () => {
      const { onPick } = renderDialog({ eligibility: noTriggers });
      fireEvent.click(card(/Classify/)[0]);
      expect(onPick).toHaveBeenCalledWith(MANIFESTS.get('tamtree.classify'));
    });
  });

  it('adds on click and closes', () => {
    const { onPick, onClose } = renderDialog();
    fireEvent.click(card(/Set Fields/)[0]);
    expect(onPick).toHaveBeenCalledWith(MANIFESTS.get('tamtree.set'));
    expect(onClose).toHaveBeenCalled();
  });

  it('says so when nothing matches', () => {
    renderDialog();
    fireEvent.change(screen.getByLabelText('Search all steps'), { target: { value: 'zzzz' } });
    expect(within(dialog()).getByText(/Nothing matches/)).toBeInTheDocument();
  });

  it('takes a caller-supplied title for insert mode', () => {
    renderDialog({ title: 'Insert a step between start and finish' });
    expect(
      screen.getByRole('dialog', { name: 'Insert a step between start and finish' }),
    ).toBeInTheDocument();
    // The search keeps its own name — the dialog is what the title describes.
    expect(screen.getByLabelText('Search all steps')).toBeInTheDocument();
  });

  it('opens with the query ⌘K handed over', () => {
    renderDialog({ initialQuery: 'sort' });
    expect(screen.getByLabelText('Search all steps')).toHaveValue('sort');
    expect(card(/Sort/)).toHaveLength(1);
  });
});
