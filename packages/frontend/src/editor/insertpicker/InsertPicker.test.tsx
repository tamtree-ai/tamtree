import { act, fireEvent, render, screen, within } from '@testing-library/react';
import { useState } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { FIELD_DRAG_MIME, fieldDragKey, type Catalog, type CatalogField, type CatalogStep } from './catalog';
import { InsertDockSlotProvider } from './dock-slot';
import { InsertPicker, type InsertPickerProps } from './InsertPicker';
import { commitField, type InsertStrategy } from './insert-strategy';

function field(partial: Partial<CatalogField> & { id: string }): CatalogField {
  return { label: partial.id, path: `["${partial.id}"]`, type: 'string', depth: 0, ...partial };
}

function step(partial: Partial<CatalogStep> & { id: string; name: string }): CatalogStep {
  return {
    kindLabel: 'HTTP',
    manifest: { category: 'Data', kind: 'action' },
    direct: true,
    live: true,
    fields: [],
    ...partial,
  };
}

// A strategy that spells deterministically and predictably, so a test can
// assert on the exact string without depending on `code-accessors.ts` —
// spelling parity itself is `insert-strategy.test.ts`'s job.
const STRATEGY: InsertStrategy = {
  verb: 'Tap, drag, or press ⏎ to drop a field into your code',
  spell: (f, s) => `${s.id}${f.path}`,
  spellIndirect: (f, s) => ({
    text: `inputs["${f.label}"]`,
    sideEffect: {
      kind: 'add-input-row',
      name: f.label,
      expression: `{{ $node("${s.id}").json${f.path} }}`,
    },
  }),
};

// Radix Tabs switches (and moves focus) on mousedown, not click — a bare
// `fireEvent.click` never dispatches mousedown (precedent: `tabs.test.tsx`'s
// own `selectTab`).
function selectTab(tab: HTMLElement) {
  fireEvent.mouseDown(tab, { button: 0 });
  fireEvent.click(tab);
}

function open(catalog: Catalog, props: Partial<InsertPickerProps> = {}) {
  const onInsert = vi.fn();
  const onIndirectInsert = vi.fn();
  const onReturnFocus = vi.fn();
  const { unmount } = render(
    <InsertPicker
      flowId="flow-1"
      catalog={catalog}
      strategy={STRATEGY}
      onInsert={onInsert}
      onIndirectInsert={onIndirectInsert}
      onReturnFocus={onReturnFocus}
      {...props}
    />,
  );
  fireEvent.click(screen.getByRole('button', { name: 'Insert data' }));
  return { onInsert, onIndirectInsert, onReturnFocus, unmount };
}

beforeEach(() => {
  localStorage.clear();
});

describe('InsertPicker — header and trigger', () => {
  it('names itself and carries the strategy verb as its subtitle', () => {
    open({ steps: [] }, {});
    expect(screen.getByRole('dialog', { name: 'Insert data' })).toBeInTheDocument();
    expect(screen.getByText(STRATEGY.verb)).toBeInTheDocument();
  });

  it('closes from its own close button', () => {
    open({ steps: [] });
    fireEvent.click(screen.getByRole('button', { name: 'Close' }));
    expect(screen.queryByText(STRATEGY.verb)).not.toBeInTheDocument();
  });

  /** The trigger is rendered inside Radix's `PopoverTrigger asChild`, which
   *  clones it with a ref and a set of props. It used to name the few it
   *  recognized and drop the rest — and the failure was quiet in the worst
   *  way, because `onClick` was one of the named ones: the popover opened, so
   *  nothing looked broken, while the anchor ref and every attribute telling a
   *  screen reader this button controls a popup went nowhere. Asserted here so
   *  a future trigger cannot regress it silently a second time. */
  it('forwards what the popover puts on it, not only what it names', () => {
    open({ steps: [] });
    const trigger = screen.getByRole('button', { name: 'Insert data' });
    expect(trigger).toHaveAttribute('aria-haspopup', 'dialog');
    expect(trigger).toHaveAttribute('aria-expanded', 'true');
  });

  it('names the destination when the caller gives it one', () => {
    open({ steps: [] }, { targetLabel: 'Field value 1' });
    expect(screen.getByText('Field value 1')).toBeInTheDocument();
    expect(screen.queryByText(STRATEGY.verb)).not.toBeInTheDocument();
  });

  it('takes the caller’s own wording for the trigger', () => {
    render(
      <InsertPicker
        flowId="flow-1"
        catalog={{ steps: [] }}
        strategy={STRATEGY}
        onInsert={vi.fn()}
        triggerLabel="Pick a field"
        triggerGlyph="↓"
        triggerVariant="bare"
      />,
    );
    expect(screen.getByRole('button', { name: 'Pick a field' })).toBeInTheDocument();
  });

  it('opens from the caller’s open prop, without a trigger click', () => {
    render(
      <InsertPicker
        flowId="flow-1"
        catalog={{ steps: [step({ id: 'trigger', name: 'trigger', fields: [field({ id: 'email' })] })] }}
        strategy={STRATEGY}
        onInsert={vi.fn()}
        open
        onOpenChange={vi.fn()}
      />,
    );
    expect(screen.getByRole('dialog', { name: 'Insert data' })).toBeInTheDocument();
    expect(screen.getByText('email')).toBeInTheDocument();
  });

  it('tells the caller when the close button fires, so a controlled field can follow', () => {
    const onOpenChange = vi.fn();
    render(
      <InsertPicker
        flowId="flow-1"
        catalog={{ steps: [] }}
        strategy={STRATEGY}
        onInsert={vi.fn()}
        open
        onOpenChange={onOpenChange}
      />,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Close' }));
    expect(onOpenChange).toHaveBeenCalledWith(false);
  });
});

describe('InsertPicker — a group that is empty for its own reason', () => {
  const emptyGroup = (extra: Partial<Catalog['steps'][number]> = {}) => ({
    steps: [step({ id: '$vars', name: 'Variables', fields: [], ...extra })],
  });

  it('falls back to the run-the-flow wording for a step', () => {
    open(emptyGroup());
    expect(screen.getByText(/Nothing is known about Variables/)).toBeInTheDocument();
  });

  it('says the group’s own reason, and offers its one way out', () => {
    const onSelect = vi.fn();
    open(
      emptyGroup({
        emptyState: {
          text: 'This flow declares no variables yet.',
          action: { label: 'Declare one in Flow settings', onSelect },
        },
      }),
    );
    expect(screen.getByText('This flow declares no variables yet.')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Declare one in Flow settings' }));
    expect(onSelect).toHaveBeenCalled();
    // The action always leads somewhere else, so the picker closes first.
    expect(screen.queryByText(STRATEGY.verb)).not.toBeInTheDocument();
  });

  it('says it is still loading rather than that nothing is known', () => {
    open(emptyGroup(), { loading: true });
    expect(screen.queryByText(/Nothing is known about/)).not.toBeInTheDocument();
    expect(screen.getByLabelText("Loading Variables's fields")).toBeInTheDocument();
  });

  /** Seen in the browser: the flow's variables are read from the draft and are
   *  never fetched, so spinning a skeleton over that group while some *step's*
   *  contract is in flight promises something that will never arrive. A group
   *  carrying its own reason already has a final answer. */
  it('never spins for a group that has its own final answer', () => {
    open(
      emptyGroup({ emptyState: { text: 'This flow declares no variables yet.' } }),
      { loading: true },
    );
    expect(screen.queryByLabelText(/Loading/)).not.toBeInTheDocument();
    expect(screen.getByText('This flow declares no variables yet.')).toBeInTheDocument();
  });
});

describe('InsertPicker — search across steps', () => {
  const CATALOG: Catalog = {
    steps: [
      step({
        id: 'trigger',
        name: 'trigger',
        fields: [field({ id: 'email' }), field({ id: 'name' })],
      }),
      step({
        id: 'set_1',
        name: 'set_1',
        fields: [field({ id: 'email' }), field({ id: 'phone' })],
      }),
    ],
  };

  it('matches by field label, path and step name — "email" finds both steps', () => {
    open(CATALOG);
    fireEvent.change(screen.getByRole('textbox', { name: 'Search fields' }), {
      target: { value: 'email' },
    });
    expect(within(screen.getByRole('group', { name: 'trigger' })).getByText('email')).toBeInTheDocument();
    expect(within(screen.getByRole('group', { name: 'set_1' })).getByText('email')).toBeInTheDocument();
    expect(screen.queryByText('phone')).not.toBeInTheDocument();
    expect(screen.queryByText('name')).not.toBeInTheDocument();
  });

  it('matching the step name surfaces every one of its fields', () => {
    open(CATALOG);
    fireEvent.change(screen.getByRole('textbox', { name: 'Search fields' }), {
      target: { value: 'set_1' },
    });
    expect(screen.queryByRole('group', { name: 'trigger' })).not.toBeInTheDocument();
    const group = screen.getByRole('group', { name: 'set_1' });
    expect(within(group).getByText('email')).toBeInTheDocument();
    expect(within(group).getByText('phone')).toBeInTheDocument();
  });

  it('says so, and names the query, when nothing matches', () => {
    open(CATALOG);
    fireEvent.change(screen.getByRole('textbox', { name: 'Search fields' }), {
      target: { value: 'nonexistent' },
    });
    expect(screen.getByText('No matches for “nonexistent”.')).toBeInTheDocument();
  });

  it('expands every group while searching, even a collapsed one', () => {
    const BIG: Catalog = {
      steps: [
        step({
          id: 'trigger',
          name: 'trigger',
          fields: Array.from({ length: 8 }, (_, i) => field({ id: `f${i}` })),
        }),
        // A second, small step so `trigger` collapses on its own field
        // count — with only one step in the catalogue, the "never opens
        // fully shut" fallback (its own describe block below) would open
        // `trigger` anyway, which is not what this test is pinning.
        step({ id: 'small', name: 'small', fields: [field({ id: 'z' })] }),
      ],
    };
    open(BIG);
    // Over the default auto-collapse threshold (5): starts collapsed.
    expect(screen.queryByText('f0')).not.toBeInTheDocument();
    fireEvent.change(screen.getByRole('textbox', { name: 'Search fields' }), {
      target: { value: 'f' },
    });
    // A search that hides a match behind a collapsed group is a search that
    // lies (design spec §A3) — so it always expands.
    expect(screen.getByText('f0')).toBeInTheDocument();
    expect(screen.getByText('f7')).toBeInTheDocument();
  });
});

describe('InsertPicker — tabs', () => {
  const CATALOG: Catalog = {
    steps: [step({ id: 'trigger', name: 'trigger', fields: [field({ id: 'email' }), field({ id: 'name' })] })],
  };

  it('counts All correctly and starts with nothing in Recent or Saved', () => {
    open(CATALOG);
    expect(screen.getByRole('tab', { name: 'All 2' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'Recent 0' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: '★ Saved 0' })).toBeInTheDocument();
  });

  it('says how to fill Recent and Saved before either has anything', () => {
    open(CATALOG);
    selectTab(screen.getByRole('tab', { name: 'Recent 0' }));
    expect(screen.getByText('Fields you insert show up here.')).toBeInTheDocument();
    selectTab(screen.getByRole('tab', { name: '★ Saved 0' }));
    expect(screen.getByText('Tap the star on any field to pin it.')).toBeInTheDocument();
  });

  it('an insert lands the field in Recent', () => {
    const { onInsert } = open(CATALOG);
    fireEvent.click(screen.getByRole('button', { name: /^email/ }));
    expect(onInsert).toHaveBeenCalledWith('trigger["email"]');

    // Reopen — the popover closed itself after the insert.
    fireEvent.click(screen.getByRole('button', { name: 'Insert data' }));
    selectTab(screen.getByRole('tab', { name: 'Recent 1' }));
    expect(screen.getByText('email')).toBeInTheDocument();
  });

  it('the star toggle saves a field, and Saved reflects it', () => {
    open(CATALOG);
    fireEvent.click(screen.getByRole('button', { name: 'Save email' }));
    selectTab(screen.getByRole('tab', { name: '★ Saved 1' }));
    expect(screen.getByText('email')).toBeInTheDocument();
    expect(screen.queryByText('name')).not.toBeInTheDocument();
  });

  it('un-starring removes it from Saved', () => {
    open(CATALOG);
    fireEvent.click(screen.getByRole('button', { name: 'Save email' }));
    fireEvent.click(screen.getByRole('button', { name: 'Remove email from Saved' }));
    selectTab(screen.getByRole('tab', { name: '★ Saved 0' }));
    expect(screen.getByText('Tap the star on any field to pin it.')).toBeInTheDocument();
  });

  it('stars persist across a remount, scoped to the flow (field-prefs.ts)', () => {
    const { unmount } = render(
      <InsertPicker flowId="flow-1" catalog={CATALOG} strategy={STRATEGY} onInsert={vi.fn()} />,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Insert data' }));
    fireEvent.click(screen.getByRole('button', { name: 'Save email' }));
    unmount();

    render(<InsertPicker flowId="flow-1" catalog={CATALOG} strategy={STRATEGY} onInsert={vi.fn()} />);
    fireEvent.click(screen.getByRole('button', { name: 'Insert data' }));
    expect(screen.getByRole('tab', { name: '★ Saved 1' })).toBeInTheDocument();
  });
});

describe('InsertPicker — auto-collapse', () => {
  it('collapses a step over the threshold and expands one at or under it', () => {
    const CATALOG: Catalog = {
      steps: [
        step({ id: 'small', name: 'small', fields: Array.from({ length: 5 }, (_, i) => field({ id: `s${i}` })) }),
        step({ id: 'big', name: 'big', fields: Array.from({ length: 6 }, (_, i) => field({ id: `b${i}` })) }),
      ],
    };
    open(CATALOG);
    expect(screen.getByText('s0')).toBeInTheDocument();
    expect(screen.queryByText('b0')).not.toBeInTheDocument();
  });

  it('the mock’s own default is overridable via autoCollapseOver', () => {
    const CATALOG: Catalog = {
      steps: [
        step({ id: 'trigger', name: 'trigger', fields: [field({ id: 'a' }), field({ id: 'b' })] }),
        // A second step that qualifies under the lowered threshold, so the
        // "never opens fully shut" fallback has nothing to do here — this
        // test is pinning the threshold override, not the fallback.
        step({ id: 'small', name: 'small', fields: [field({ id: 'z' })] }),
      ],
    };
    open(CATALOG, { autoCollapseOver: 1 });
    expect(screen.queryByText('a')).not.toBeInTheDocument();
  });

  /* A picker that opens fully shut reads as empty rather than organized —
   * real API responses routinely carry more than `autoCollapseOver` fields
   * on every step, and a reader should never have to click just to find out
   * the picker has anything in it at all. */
  describe('never opens fully shut', () => {
    it('opens the sole step anyway when it alone is over the threshold', () => {
      const CATALOG: Catalog = {
        steps: [
          step({ id: 'big', name: 'big', fields: Array.from({ length: 6 }, (_, i) => field({ id: `b${i}` })) }),
        ],
      };
      open(CATALOG);
      expect(screen.getByText('b0')).toBeInTheDocument();
    });

    it('opens the first step when every step is over the threshold, and a reader can still expand another by hand', () => {
      const CATALOG: Catalog = {
        steps: [
          step({ id: 'first', name: 'first', fields: Array.from({ length: 6 }, (_, i) => field({ id: `f${i}` })) }),
          step({ id: 'second', name: 'second', fields: Array.from({ length: 6 }, (_, i) => field({ id: `g${i}` })) }),
        ],
      };
      open(CATALOG);
      expect(screen.getByText('f0')).toBeInTheDocument();
      expect(screen.queryByText('g0')).not.toBeInTheDocument();
      fireEvent.click(screen.getByRole('button', { name: /second/ }));
      expect(screen.getByText('g0')).toBeInTheDocument();
      // The fallback-opened step can still be shut by hand — it is today's
      // ordinary manual-toggle state, not a floor nothing can go below.
      fireEvent.click(screen.getByRole('button', { name: /first/ }));
      expect(screen.queryByText('f0')).not.toBeInTheDocument();
    });

    it('does not force anything open once a step already qualifies by field count', () => {
      // Covered by the auto-collapse describe's own first test too, but
      // pinned here against the fallback specifically: `small` already
      // satisfies `anySmallOpen`, so `big` gets no special treatment for
      // merely being first.
      const CATALOG: Catalog = {
        steps: [
          step({ id: 'big', name: 'big', fields: Array.from({ length: 6 }, (_, i) => field({ id: `b${i}` })) }),
          step({ id: 'small', name: 'small', fields: [field({ id: 'a' })] }),
        ],
      };
      open(CATALOG);
      expect(screen.queryByText('b0')).not.toBeInTheDocument();
      expect(screen.getByText('a')).toBeInTheDocument();
    });

    it('an empty group does not count as already-open, so a large sibling still opens', () => {
      const CATALOG: Catalog = {
        steps: [
          step({
            id: 'first',
            name: 'first',
            fields: Array.from({ length: 6 }, (_, i) => field({ id: `f${i}` })),
          }),
          step({
            id: '$vars',
            name: 'Variables',
            fields: [],
            emptyState: { text: 'This flow declares no variables yet.' },
          }),
        ],
      };
      open(CATALOG);
      expect(screen.getByText('f0')).toBeInTheDocument();
      expect(screen.getByText('This flow declares no variables yet.')).toBeInTheDocument();
    });

    it('opens the first oversized group even when an empty warn-group is listed first', () => {
      const CATALOG: Catalog = {
        steps: [
          step({
            id: '$vars',
            name: 'Variables',
            fields: [],
            emptyState: { text: 'This flow declares no variables yet.' },
          }),
          step({
            id: 'fetch',
            name: 'fetch',
            fields: Array.from({ length: 6 }, (_, i) => field({ id: `g${i}` })),
          }),
        ],
      };
      open(CATALOG);
      expect(screen.getByText('This flow declares no variables yet.')).toBeInTheDocument();
      expect(screen.getByText('g0')).toBeInTheDocument();
    });
  });
});

describe('InsertPicker — keyboard contract (§A4)', () => {
  const CATALOG: Catalog = {
    steps: [
      step({
        id: 'trigger',
        name: 'trigger',
        fields: [field({ id: 'email' }), field({ id: 'name' }), field({ id: 'phone' })],
      }),
    ],
  };

  it('opens with the first row already highlighted, and ↑/↓ move it across the flattened rows', () => {
    open(CATALOG);
    const listbox = screen.getByRole('listbox', { name: 'Insertable fields' });
    // The mock's own default: the top row is highlighted the moment the
    // picker opens, with no key pressed yet.
    const initial = listbox.getAttribute('aria-activedescendant');
    expect(initial).toBe('insert-picker-row-trigger::email');
    fireEvent.keyDown(listbox, { key: 'ArrowDown' });
    expect(listbox.getAttribute('aria-activedescendant')).toBe('insert-picker-row-trigger::name');
    fireEvent.keyDown(listbox, { key: 'ArrowDown' });
    expect(listbox.getAttribute('aria-activedescendant')).toBe('insert-picker-row-trigger::phone');
    fireEvent.keyDown(listbox, { key: 'ArrowUp' });
    expect(listbox.getAttribute('aria-activedescendant')).toBe('insert-picker-row-trigger::name');
  });

  it('⏎ inserts the highlighted row and closes', () => {
    const { onInsert } = open(CATALOG);
    const listbox = screen.getByRole('listbox', { name: 'Insertable fields' });
    fireEvent.keyDown(listbox, { key: 'Enter' });
    expect(onInsert).toHaveBeenCalledWith('trigger["email"]');
    expect(screen.queryByText(STRATEGY.verb)).not.toBeInTheDocument();
  });

  it('⌘/Ctrl-⏎ inserts and keeps the picker open', () => {
    const { onInsert } = open(CATALOG);
    const listbox = screen.getByRole('listbox', { name: 'Insertable fields' });
    fireEvent.keyDown(listbox, { key: 'ArrowDown' });
    fireEvent.keyDown(listbox, { key: 'Enter', metaKey: true });
    expect(onInsert).toHaveBeenCalledWith('trigger["name"]');
    expect(screen.getByText(STRATEGY.verb)).toBeInTheDocument();
  });

  it('the highlight resets to the top on every filter change', () => {
    open(CATALOG);
    const listbox = screen.getByRole('listbox', { name: 'Insertable fields' });
    fireEvent.keyDown(listbox, { key: 'ArrowDown' });
    fireEvent.keyDown(listbox, { key: 'ArrowDown' });
    const beforeSearch = listbox.getAttribute('aria-activedescendant');
    fireEvent.change(screen.getByRole('textbox', { name: 'Search fields' }), {
      target: { value: 'email' },
    });
    fireEvent.keyDown(listbox, { key: 'ArrowDown' });
    expect(listbox.getAttribute('aria-activedescendant')).not.toBe(beforeSearch);
  });

  it('`/` focuses the search box from elsewhere in the picker', () => {
    open(CATALOG);
    const listbox = screen.getByRole('listbox', { name: 'Insertable fields' });
    fireEvent.keyDown(listbox, { key: '/' });
    expect(screen.getByRole('textbox', { name: 'Search fields' })).toHaveFocus();
  });
});

describe('InsertPicker — D-CN1 option 2: indirect steps', () => {
  const CATALOG: Catalog = {
    steps: [
      step({ id: 'fetch_user', name: 'fetch_user', direct: true, fields: [] }),
      step({
        id: 'trigger',
        name: 'trigger',
        direct: false,
        live: false,
        fields: [field({ id: 'email' })],
      }),
    ],
  };

  it('marks a step the sandbox cannot read directly as "needs a row"', () => {
    open(CATALOG);
    expect(within(screen.getByRole('group', { name: 'trigger' })).getByText('needs a row')).toBeInTheDocument();
    expect(screen.queryByText('needs a row', { selector: '[role=group][aria-label="fetch_user"] *' })).toBeNull();
  });

  it('picking an indirect field inserts through spellIndirect and asks the caller to create the row', async () => {
    const { onInsert, onIndirectInsert, onReturnFocus } = open(CATALOG);
    fireEvent.click(screen.getByRole('button', { name: /^email/ }));
    expect(onInsert).toHaveBeenCalledWith('inputs["email"]');
    expect(onIndirectInsert).toHaveBeenCalledWith({
      field: expect.objectContaining({ id: 'email' }),
      step: expect.objectContaining({ id: 'trigger' }),
      sideEffect: {
        kind: 'add-input-row',
        name: 'email',
        expression: '{{ $node("trigger").json["email"] }}',
      },
    });
    await vi.waitFor(() => expect(onReturnFocus).toHaveBeenCalled());
  });
});

describe('InsertPicker — empty catalogue and empty steps', () => {
  it('warns, and says why, rather than showing nothing', () => {
    open({ steps: [] });
    expect(screen.getByText('Nothing is wired into this step yet, so it receives no items.')).toBeInTheDocument();
    // No search box over an empty catalogue — nothing to search.
    expect(screen.queryByRole('textbox', { name: 'Search fields' })).not.toBeInTheDocument();
  });

  it('a step with nothing known still gets a row, with the way to fix it', () => {
    const CATALOG: Catalog = {
      steps: [step({ id: 'mystery', name: 'mystery', live: false, fields: [] })],
    };
    render(<InsertPicker flowId="flow-1" catalog={CATALOG} strategy={STRATEGY} onInsert={vi.fn()} />);
    fireEvent.click(screen.getByRole('button', { name: 'Insert data' }));
    expect(screen.getByRole('group', { name: 'mystery' })).toBeInTheDocument();
    expect(
      screen.getByText(/Nothing is known about mystery's output yet/),
    ).toBeInTheDocument();
  });
});

describe('InsertPicker — footer snippets', () => {
  it('offers the strategy’s snippet, and inserts it verbatim', () => {
    const CATALOG: Catalog = {
      steps: [step({ id: 'trigger', name: 'trigger', fields: [field({ id: 'email' })] })],
      snippets: [{ id: 'loop-over-items', label: 'Loop over every item instead of just the first', text: 'LOOP_TEXT' }],
    };
    const { onInsert } = open(CATALOG);
    fireEvent.click(screen.getByRole('button', { name: /Loop over every item/ }));
    expect(onInsert).toHaveBeenCalledWith('LOOP_TEXT');
  });

  it('a navigation snippet closes, then goes, and does not insert', () => {
    const onSelect = vi.fn();
    const CATALOG: Catalog = {
      steps: [step({ id: 'trigger', name: 'trigger', fields: [field({ id: 'email' })] })],
      snippets: [{ id: 'declare-variable', label: 'Declare one in Flow settings', onSelect }],
    };
    const { onInsert } = open(CATALOG);
    fireEvent.click(screen.getByRole('button', { name: 'Declare one in Flow settings' }));
    expect(onSelect).toHaveBeenCalled();
    expect(onInsert).not.toHaveBeenCalled();
    expect(screen.queryByText(STRATEGY.verb)).not.toBeInTheDocument();
  });
});

describe('InsertPicker — accessibility (§A5)', () => {
  const CATALOG: Catalog = {
    steps: [step({ id: 'trigger', name: 'trigger', fields: [field({ id: 'email', sample: 'ada@example.com' })] })],
  };

  it('rows sit in a listbox, grouped under a named group', () => {
    open(CATALOG);
    expect(screen.getByRole('listbox', { name: 'Insertable fields' })).toBeInTheDocument();
    expect(screen.getByRole('group', { name: 'trigger' })).toBeInTheDocument();
    expect(screen.getByRole('option')).toBeInTheDocument();
  });

  it('a sample is rendered as text, never markup', () => {
    open(CATALOG);
    expect(screen.getByText('ada@example.com').tagName).not.toBe('SCRIPT');
    expect(screen.getByText('ada@example.com').innerHTML).toBe('ada@example.com');
  });
});

/* Phase 3 — the frame decision itself is `frame.test.ts`'s job (a pure
 * function, its own file, its own tests, per the plan's "Done when"). What
 * belongs here is that `InsertPicker` actually renders the frame it decides
 * on, and that all three render the *same* rows off the same `Catalog`. */
describe('InsertPicker — frames (Phase 3)', () => {
  /** Pins the `matchMedia` queries `frame.ts` reads to a single width,
   *  `InsertDataMenu.test.tsx`'s own `setNarrow` generalized to answer both
   *  the `max-width` (sheet) and `min-width` (dock) queries `usePickerFrame`
   *  asks. */
  function stubViewportWidth(width: number) {
    vi.stubGlobal(
      'matchMedia',
      vi.fn().mockImplementation((query: string) => {
        const max = /max-width:\s*(\d+)px/.exec(query);
        const min = /min-width:\s*(\d+)px/.exec(query);
        const matches = max ? width <= Number(max[1]) : min ? width >= Number(min[1]) : false;
        return { matches, media: query, addEventListener: vi.fn(), removeEventListener: vi.fn() };
      }),
    );
  }
  afterEach(() => vi.unstubAllGlobals());

  const CATALOG: Catalog = {
    steps: [step({ id: 'trigger', name: 'trigger', fields: [field({ id: 'email' })] })],
  };

  it('is a bottom sheet under 1024px — InsertDataMenu’s T3.11 pattern', () => {
    stubViewportWidth(800);
    open(CATALOG);
    expect(screen.getByRole('dialog', { name: 'Insert data' })).toBeInTheDocument();
    expect(screen.getByText('email')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Close the data picker' }));
    expect(screen.queryByRole('dialog', { name: 'Insert data' })).toBeNull();
  });

  it('stays a popover between 1024 and 1280px, opted in or not', () => {
    stubViewportWidth(1100);
    open(CATALOG, { wantsDock: true, overlayHost: document.body });
    expect(screen.getByRole('dialog', { name: 'Insert data' })).toBeInTheDocument();
    expect(screen.queryByRole('region', { name: 'Insert data' })).toBeNull();
  });

  it('stays a popover at 1280px+ without the caller opting in', () => {
    stubViewportWidth(1600);
    open(CATALOG);
    expect(screen.getByRole('dialog', { name: 'Insert data' })).toBeInTheDocument();
    expect(screen.queryByRole('region', { name: 'Insert data' })).toBeNull();
  });

  it('degrades to a popover when opted in but given nowhere to dock', () => {
    stubViewportWidth(1600);
    open(CATALOG, { wantsDock: true });
    expect(screen.getByRole('dialog', { name: 'Insert data' })).toBeInTheDocument();
  });

  it('docks at 1280px+ when opted in and given a mount point', () => {
    stubViewportWidth(1600);
    const onDockOpenChange = vi.fn();
    open(CATALOG, { wantsDock: true, overlayHost: document.body, onDockOpenChange });
    const dock = screen.getByRole('region', { name: 'Insert data' });
    expect(dock).toBeInTheDocument();
    expect(within(dock).getByText('email')).toBeInTheDocument();
    // Shares the inspector's own gutter arithmetic — its right edge is the
    // inspector box's own left edge, `--inspector-w` (`InsertPicker.tsx`'s own
    // comment explains why that already leaves the card its usual gutter).
    expect(dock.style.right).toBe('var(--inspector-w)');
    expect(onDockOpenChange).toHaveBeenCalledWith(true);
    // The dock is a full-height column (`top-3`/`bottom-3`). The list fills
    // it; the 360px cap is the popover's, and leaving it on would park the
    // snippet footer halfway down an empty panel.
    const listbox = within(dock).getByRole('listbox', { name: 'Insertable fields' });
    expect(listbox.className).toContain('flex-1');
    expect(listbox.className).not.toContain('max-h-[360px]');
  });

  it('stays open inside the panel’s dock slot — a vacant slot is not eviction', async () => {
    stubViewportWidth(1600);
    function Controlled() {
      const [open, setOpen] = useState(false);
      return (
        <InsertDockSlotProvider>
          <InsertPicker
            flowId="flow-1"
            catalog={CATALOG}
            strategy={STRATEGY}
            onInsert={vi.fn()}
            wantsDock
            overlayHost={document.body}
            targetLabel="Field value 1"
            open={open}
            onOpenChange={setOpen}
          />
        </InsertDockSlotProvider>
      );
    }
    render(<Controlled />);
    fireEvent.click(screen.getByRole('button', { name: 'Insert data' }));
    expect(screen.getByRole('region', { name: 'Insert data' })).toBeInTheDocument();
    await act(async () => {});
    expect(screen.getByRole('region', { name: 'Insert data' })).toBeInTheDocument();
    expect(screen.getByText('email')).toBeInTheDocument();
  });

  it('a second trigger evicts the first rather than stacking two docks', async () => {
    stubViewportWidth(1600);
    render(
      <InsertDockSlotProvider>
        <InsertPicker
          flowId="flow-1"
          catalog={CATALOG}
          strategy={STRATEGY}
          onInsert={vi.fn()}
          wantsDock
          overlayHost={document.body}
          targetLabel="Field value 1"
        />
        <InsertPicker
          flowId="flow-1"
          catalog={CATALOG}
          strategy={STRATEGY}
          onInsert={vi.fn()}
          wantsDock
          overlayHost={document.body}
          targetLabel="Field value 2"
        />
      </InsertDockSlotProvider>,
    );
    const triggers = screen.getAllByRole('button', { name: 'Insert data' });
    fireEvent.click(triggers[0]!);
    await act(async () => {});
    expect(screen.getByText('Drops into')).toBeInTheDocument();
    expect(screen.getByText('Field value 1')).toBeInTheDocument();
    fireEvent.click(triggers[1]!);
    await act(async () => {});
    expect(screen.getByText('Field value 2')).toBeInTheDocument();
    expect(screen.queryByText('Field value 1')).toBeNull();
    expect(screen.getAllByRole('region', { name: 'Insert data' })).toHaveLength(1);
  });

  it('keeps the popover list capped so the footer sits under the rows, not a tall empty column', () => {
    stubViewportWidth(1100);
    open(CATALOG);
    const listbox = screen.getByRole('listbox', { name: 'Insertable fields' });
    expect(listbox.className).toContain('max-h-[360px]');
    expect(listbox.className).not.toContain('flex-1');
  });

  it('tells the caller when the dock closes, and only the dock ever calls back', () => {
    stubViewportWidth(1600);
    const onDockOpenChange = vi.fn();
    open(CATALOG, { wantsDock: true, overlayHost: document.body, onDockOpenChange });
    onDockOpenChange.mockClear();
    fireEvent.click(screen.getByRole('button', { name: 'Close' }));
    expect(onDockOpenChange).toHaveBeenCalledWith(false);
  });

  it('renders the same rows in all three frames — only the chrome differs', () => {
    stubViewportWidth(800);
    const sheet = open(CATALOG);
    expect(screen.getByText('email')).toBeInTheDocument();
    sheet.unmount();

    stubViewportWidth(1100);
    const popover = open(CATALOG);
    expect(screen.getByText('email')).toBeInTheDocument();
    popover.unmount();

    stubViewportWidth(1600);
    const dock = open(CATALOG, { wantsDock: true, overlayHost: document.body });
    expect(screen.getByText('email')).toBeInTheDocument();
    dock.unmount();
  });
});

/* Phase 5 — drag and drop (D-CN3). `resolvePickerFrame`/`usePickerFrame` are
 * `frame.test.ts`'s own job; what belongs here is that `FieldRow` only
 * advertises a drag under `(pointer: fine)`, and that the payload it sets is
 * exactly what `resolveFieldDragKey`/`commitField` (the drop side, wired in
 * `CodePane`/`CodeWorkspace`) expect. */
describe('InsertPicker — drag (Phase 5, D-CN3)', () => {
  function stubPointer(fine: boolean) {
    vi.stubGlobal(
      'matchMedia',
      vi.fn().mockImplementation((query: string) => ({
        matches: query === '(pointer: fine)' ? fine : false,
        media: query,
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
      })),
    );
  }
  afterEach(() => vi.unstubAllGlobals());

  const CATALOG: Catalog = {
    steps: [step({ id: 'trigger', name: 'trigger', fields: [field({ id: 'email' })] })],
  };

  it('is not draggable under a coarse-pointer match', () => {
    stubPointer(false);
    open(CATALOG);
    const row = screen.getByText('email').closest('[role="option"]');
    expect(row?.getAttribute('draggable')).not.toBe('true');
  });

  it('is draggable under a fine-pointer match, and carries the field key plus the spelled fallback', () => {
    stubPointer(true);
    open(CATALOG);
    const row = screen.getByText('email').closest('[role="option"]')!;
    expect(row.getAttribute('draggable')).toBe('true');

    const setData = vi.fn();
    fireEvent.dragStart(row, { dataTransfer: { setData, effectAllowed: '' } });
    expect(setData).toHaveBeenCalledWith(FIELD_DRAG_MIME, fieldDragKey('trigger', 'email'));
    expect(setData).toHaveBeenCalledWith('text/plain', STRATEGY.spell(field({ id: 'email' }), step({ id: 'trigger', name: 'trigger' })));
  });

  it('the text/plain fallback is the identical string a tap or drop would commit through the strategy', () => {
    const indirectCatalog: Catalog = {
      steps: [
        step({ id: 'earlier', name: 'earlier', direct: false, fields: [field({ id: 'email' })] }),
      ],
    };
    stubPointer(true);
    open(indirectCatalog);
    const row = screen.getByText('email').closest('[role="option"]')!;
    const setData = vi.fn();
    fireEvent.dragStart(row, { dataTransfer: { setData, effectAllowed: '' } });
    const expected = commitField(indirectCatalog.steps[0], indirectCatalog.steps[0].fields[0], STRATEGY);
    expect(setData).toHaveBeenCalledWith('text/plain', expected?.text);
  });
});
