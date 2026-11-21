import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { Tabs, TabCount, TabsContent, TabsList, TabsTrigger } from './tabs';

// Radix Tabs switches (and moves focus) on mousedown, not click — a bare
// fireEvent.click never dispatches mousedown (precedent: RuleGroups.test.tsx
// `switchTab`).
function selectTab(tab: HTMLElement) {
  fireEvent.mouseDown(tab, { button: 0 });
  fireEvent.click(tab);
}

function renderTabs(variant?: 'segmented' | 'underline') {
  return render(
    <Tabs defaultValue="a">
      <TabsList aria-label="Demo tabs" variant={variant}>
        <TabsTrigger value="a">
          All <TabCount count={4} active />
        </TabsTrigger>
        <TabsTrigger value="b">
          Recent <TabCount count={1} />
        </TabsTrigger>
      </TabsList>
      <TabsContent value="a">panel a</TabsContent>
      <TabsContent value="b">panel b</TabsContent>
    </Tabs>,
  );
}

describe('Tabs', () => {
  it('segmented (default) renders the pill-tray classes, unchanged', () => {
    renderTabs();
    const list = screen.getByRole('tablist');
    expect(list.className).toContain('rounded-xl');
    expect(list.className).toContain('bg-surface-2');
    expect(list.className).not.toContain('border-b');
  });

  it('underline renders a bordered row instead of the pill tray', () => {
    renderTabs('underline');
    const list = screen.getByRole('tablist');
    expect(list.className).toContain('border-b');
    expect(list.className).not.toContain('bg-surface-2');
  });

  it('keeps Radix roving-tabindex wiring in the underline variant', () => {
    // jsdom can't simulate Radix's real arrow-key focus movement (it depends
    // on browser focus semantics jsdom only partially emulates), so this
    // asserts the mechanism arrow-key nav is actually built on: after a
    // selection, exactly the active tab is in the tab order (tabIndex 0) and
    // the inactive one is pulled out of it (tabIndex -1) — the
    // roving-tabindex pattern Radix provides for free, which a hand-rolled
    // `role="tablist"` would lose.
    renderTabs('underline');
    const first = screen.getByRole('tab', { name: /All/ });
    const second = screen.getByRole('tab', { name: /Recent/ });
    selectTab(second);
    expect(second).toHaveAttribute('tabindex', '0');
    expect(first).toHaveAttribute('tabindex', '-1');
    selectTab(first);
    expect(first).toHaveAttribute('tabindex', '0');
    expect(second).toHaveAttribute('tabindex', '-1');
  });

  it('switches panels on click, keeping only the active one mounted', () => {
    renderTabs('underline');
    expect(screen.getByText('panel a')).toBeInTheDocument();
    expect(screen.queryByText('panel b')).not.toBeInTheDocument();
    selectTab(screen.getByRole('tab', { name: /Recent/ }));
    expect(screen.queryByText('panel a')).not.toBeInTheDocument();
    expect(screen.getByText('panel b')).toBeInTheDocument();
  });
});

describe('TabCount', () => {
  it('steps up to full ink with the active tab, and stays neutral (T11)', () => {
    render(<TabCount count={9} active />);
    const count = screen.getByText('9');
    expect(count.className).toContain('text-ink');
    expect(count.className).not.toContain('brand');
  });

  it('defaults to the neutral tone when not active', () => {
    render(<TabCount count={2} />);
    expect(screen.getByText('2').className).toContain('bg-surface-2');
  });
});
