import { act, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

import { MetaBar, StatusDot } from './meta-bar';
import { PageActions } from './page-actions';
import { PageHeader } from './page-header';
import { Section } from './section';
import { StickyActionBar } from './sticky-action-bar';

const router = (ui: React.ReactNode) => render(<MemoryRouter>{ui}</MemoryRouter>);

describe('MetaBar', () => {
  it('renders each fact and drops falsy ones', () => {
    render(<MetaBar items={['v3', null, 'Used by 2 workflows', false, '']} />);
    expect(screen.getByText('v3')).toBeInTheDocument();
    expect(screen.getByText('Used by 2 workflows')).toBeInTheDocument();
  });

  it('renders nothing at all when every item is falsy', () => {
    const { container } = render(<MetaBar items={[null, false, '']} />);
    expect(container).toBeEmptyDOMElement();
  });

  it('hides the separators from assistive tech', () => {
    render(<MetaBar items={['a', 'b']} />);
    // The `·` between items is decorative; only the facts are announced.
    const dots = screen.getAllByText('·', { ignore: false });
    dots.forEach((dot) => expect(dot).toHaveAttribute('aria-hidden'));
  });

  it('trails each fact with its separator, and hides one whose next fact wrapped', () => {
    // jsdom has no layout, so the row's geometry is stubbed per fact: `a` and
    // `b` share the first line, `c` starts a second one under them.
    const top: Record<string, number> = { a: 0, b: 2, c: 28 };
    const fact = (el: HTMLElement) => (el.firstChild?.textContent ?? '').trim();
    const spyTop = vi.spyOn(HTMLElement.prototype, 'offsetTop', 'get').mockImplementation(function (this: HTMLElement) {
      return top[fact(this)] ?? 0;
    });
    const spyHeight = vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockReturnValue(20);
    try {
      render(<MetaBar items={['a', 'b', 'c']} />);
      const dots = screen.getAllByText('·');
      expect(dots).toHaveLength(2);
      // Trailing, not leading: the separator lives with the fact before it.
      expect(dots[0].parentElement).toHaveTextContent('a·');
      expect(dots[0]).not.toHaveAttribute('data-wrapped');
      expect(dots[1]).toHaveAttribute('data-wrapped');
    } finally {
      spyTop.mockRestore();
      spyHeight.mockRestore();
    }
  });
});

describe('StatusDot', () => {
  it('always renders the label, never colour alone (TC-D9)', () => {
    render(<StatusDot tone="good" label="Active" />);
    expect(screen.getByText('Active')).toBeInTheDocument();
  });

  it('carries the halo for the tone it was given', () => {
    const { container } = render(<StatusDot tone="danger" label="Failing" />);
    const dot = container.querySelector('[aria-hidden]');
    expect(dot?.className).toContain('bg-danger');
    expect(dot?.className).toContain('var(--danger-soft)');
  });
});

describe('PageHeader', () => {
  it('renders title, lede, eyebrow and actions', () => {
    router(
      <PageHeader
        eyebrow={<MetaBar items={['v3']} />}
        title="Refund Assistant"
        lede="Reads a refund request and decides."
        actions={<button type="button">Test</button>}
      />,
    );
    expect(screen.getByRole('heading', { name: 'Refund Assistant', level: 1 })).toBeInTheDocument();
    expect(screen.getByText('Reads a refund request and decides.')).toBeInTheDocument();
    expect(screen.getByText('v3')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Test' })).toBeInTheDocument();
  });

  /* Meridian ships one family, so there is no display face to opt into — the
     page title is distinguished by size alone: 24px open (7bc63e0c; 28px
     --t-display was too heavy beside the band), the largest type on a page. */
  it('sets the page title at the scale ceiling', () => {
    router(<PageHeader title="Refund Assistant" />);
    const heading = screen.getByRole('heading', { level: 1 });
    expect(heading.className).not.toContain('font-display');
    expect(heading.className).toContain('text-[24px]');
  });

  /* The initial is brand-coloured and one step larger. It is split in the tree
     rather than drawn with `::first-letter`, so the thing to hold is that the
     heading's accessible name comes through the split unbroken — both halves
     are inline, so it is still one string and not "R efund Assistant". */
  it('caps the title with a brand-coloured initial, and keeps the name whole', () => {
    router(<PageHeader title="Refund Assistant" />);
    const heading = screen.getByRole('heading', { level: 1, name: 'Refund Assistant' });
    const cap = within(heading).getByText('R');
    // The accent itself, not the darker text step: large bold text needs 3:1.
    expect(cap.className).toContain('text-brand');
    expect(cap.className).not.toContain('text-brand-ink');
    expect(cap.className).toContain('text-[1.15em]');
    expect(heading.textContent).toBe('Refund Assistant');
  });

  /* A detail hero passes an element, not a string: an `IdentityTile` beside the
     record's name. The cap belongs to the name, and the walk gets there by
     descending through `children` only — a tile renders its own initials, so
     nothing the walk can see belongs to it. */
  /* D9: "Learn more" is set in the lede's ink with a quiet underline, not in
     brand, so it stops competing with the primary button. */
  it('sets the docs link in the lede ink, underlined, not in brand', () => {
    router(<PageHeader title="Workflows" lede="Wire your agents together." docs="user-guide/workflows" />);
    const link = screen.getByRole('link', { name: 'Learn more about Workflows' });
    expect(link.className).toContain('text-ink-2');
    expect(link.className).toContain('underline');
    expect(link.className).not.toContain('text-brand');
  });

  it('caps the record name, not the identity tile beside it', () => {
    const Tile = () => <span data-testid="tile">EX</span>;
    router(
      <PageHeader
        title={
          <span className="flex items-center gap-3">
            <Tile />
            expense-desk
          </span>
        }
      />,
    );
    const heading = screen.getByRole('heading', { level: 1 });
    expect(screen.getByTestId('tile').textContent).toBe('EX');
    expect(within(heading).getByText('e').className).toContain('text-brand');
    expect(heading.textContent).toBe('EXexpense-desk');
  });

  /* The rail's own icon for this destination, dropped behind the title as a
     watermark. A record one level down keeps its IdentityTile — the same mark
     a click apart would say a detail page is a second copy of the listing. */
  it('watermarks a listing with the nav destination icon, and not a record inside it', () => {
    const { container, unmount } = render(
      <MemoryRouter initialEntries={['/agents']}>
        <PageHeader title="Agents" />
      </MemoryRouter>,
    );
    const mark = container.querySelector('header > svg');
    expect(mark).not.toBeNull();
    expect(mark).toHaveAttribute('aria-hidden');
    // behind the words, and out of the way of the pointer
    expect(mark?.getAttribute('class')).toContain('-z-10');
    expect(mark?.getAttribute('class')).toContain('pointer-events-none');
    // decoration only: the hero's name is still the title alone
    expect(screen.getByRole('heading', { level: 1 })).toHaveAccessibleName('Agents');
    unmount();

    render(
      <MemoryRouter initialEntries={['/agents/019f96f2']}>
        <PageHeader title="Refund assessor" />
      </MemoryRouter>,
    );
    expect(document.querySelector('header > svg')).toBeNull();
  });

  /* One implementation of the cluster, not two: the in-page hero and the shell
     header's action slot both go through `PageActions`, so they cannot drift
     apart in gap or alignment. */
  it('renders its actions through the PageActions cluster', () => {
    router(<PageHeader title="X" actions={<button type="button">Save</button>} />);
    const cluster = screen.getByRole('button', { name: 'Save' }).parentElement;
    expect(cluster?.className).toContain('justify-end');
    expect(cluster?.className).toContain('gap-2');
  });

  it('renders the back link only when asked', () => {
    const { rerender } = router(<PageHeader title="X" />);
    expect(screen.queryByRole('link')).not.toBeInTheDocument();
    rerender(
      <MemoryRouter>
        <PageHeader title="X" back={{ to: '/agents', label: 'Agents' }} />
      </MemoryRouter>,
    );
    expect(screen.getByRole('link', { name: /Agents/ })).toHaveAttribute('href', '/agents');
  });

  /* A scrolled hero narrows: the eyebrow and the lede fold away and the title
     steps down, because on a scrolled form the only parts still working are
     "which record am I in" and "save it".

     jsdom lays nothing out, so the harness plays the browser: the hero rests
     32px down (the page frame's padding), it sticks at the top, and — the part
     that matters — scroll anchoring takes the height the collapse gave back out
     of `scrollTop`, exactly as Chrome does. That is the feedback loop that made
     the first version of this flicker: collapse on contact, and the pullback
     un-sticks the hero, which expands it, which pushes `scrollTop` back up. The
     `flips` count is what holds the fix honest — a settle is one change of
     height, and the bug was thirty-two. */
  const scrollHarness = async () => {
    render(
      <MemoryRouter>
        <div data-testid="scroller" style={{ overflowY: 'auto' }}>
          <PageHeader
            sticky
            eyebrow={<MetaBar items={['v3']} />}
            title="Refund Assistant"
            lede="Reads a refund request and decides."
            actions={<button type="button">Save</button>}
          />
        </div>
      </MemoryRouter>,
    );
    const REST = 32; // the page frame's padding, i.e. how far it falls before it sticks
    const FULL = 140;
    const BAR = 85;

    const scroller = screen.getByTestId('scroller');
    const header = screen.getByRole('banner');
    const condensed = () => header.className.includes('py-2.5');
    const height = () => (condensed() ? BAR : FULL);
    const seen: number[] = [];
    let top = 0;

    scroller.getBoundingClientRect = () => ({ top: 0, height: 900 }) as DOMRect;
    header.getBoundingClientRect = () =>
      ({ top: Math.max(0, REST - top), height: height() }) as DOMRect;
    Object.defineProperty(scroller, 'scrollTop', { get: () => top, configurable: true });

    // One `act` per frame, not one around the loop: React flushes at the act
    // boundary, and a harness that cannot see the height change it caused
    // cannot model the browser reacting to it either.
    const frame = async (work: () => void) => {
      await act(async () => {
        work();
        await new Promise((resolve) => requestAnimationFrame(resolve));
      });
    };

    const scrollTo = async (to: number) => {
      top = to;
      seen.push(height()); // the height it starts this scroll at
      await frame(() => scroller.dispatchEvent(new Event('scroll')));
      for (let i = 0; i < 12; i++) {
        const prev = seen[seen.length - 1];
        const now = height();
        seen.push(now);
        if (now === prev) {
          await frame(() => {});
          continue;
        }
        // Scroll anchoring: the browser holds the content still by taking the
        // height the hero just gave up back out of the offset. Settling means
        // surviving this, which is the whole point of the harness.
        top = Math.max(0, top - (prev - now));
        await frame(() => scroller.dispatchEvent(new Event('scroll')));
      }
    };

    // One measuring tick at rest, now that the box has a size. The component
    // takes this reading on mount against a real layout; jsdom has none until
    // the stubs above are in place, and without it the hero never learns where
    // it comes to rest. (Degrading gracefully when that reading is unavailable
    // is deliberate — it condenses a frame's-worth early and re-measures the
    // next time it is expanded and unstuck — but it is not what is under test
    // here.)
    await frame(() => scroller.dispatchEvent(new Event('scroll')));
    seen.length = 0;

    return {
      header,
      scrollTo,
      condensed,
      offset: () => top,
      flips: () => seen.filter((h, i) => i > 0 && h !== seen[i - 1]).length,
    };
  };

  it('is the full hero until the page has scrolled a hero past it', async () => {
    const { header, scrollTo, flips } = await scrollHarness();
    expect(header.className).toContain('sticky');
    // Stuck, but only just. The band exists so that the collapse cannot undo
    // the scroll that caused it, and 171 is inside it.
    await scrollTo(171);
    expect(screen.getByRole('heading', { level: 1 }).className).toContain('text-[24px]');
    expect(screen.getByText('v3').closest('.grid')?.className).toContain('grid-rows-[1fr]');
    expect(flips()).toBe(0);
  });

  it('narrows to a bar, once, when the page is a hero-height past it', async () => {
    const { header, scrollTo, flips } = await scrollHarness();
    await scrollTo(173);

    expect(header.className).toContain('py-2.5');
    expect(header.className).not.toContain('py-3');
    // One step down the scale, not two: 16px is what a card title is set at.
    expect(screen.getByRole('heading', { level: 1 }).className).toContain('text-xl');
    expect(screen.getByRole('heading', { level: 1 }).className).not.toContain('text-[24px]');
    // Folded, not unmounted: the facts and the prose stay in the DOM and in the
    // a11y tree, so tabbing back into them scrolls the hero open again.
    const fold = (text: string) => screen.getByText(text).closest('.grid')?.className;
    expect(fold('v3')).toContain('grid-rows-[0fr]');
    expect(fold('Reads a refund request and decides.')).toContain('grid-rows-[0fr]');
    // The cluster is the whole point of pinning it — it never folds.
    expect(screen.getByRole('button', { name: 'Save' })).toBeInTheDocument();
    expect(flips()).toBe(1);
  });

  it('does not flicker in the band the collapse itself could undo', async () => {
    // The regression, and the reason the band is a hero tall. 40 is eight
    // pixels past the point the hero sticks — collapse there and anchoring
    // drags the offset back below it, un-sticking the hero, which expands it,
    // which pushes the offset up, at 60fps. Measured in Chrome before the fix:
    // 32 changes of height and no settle. The hero stays whole here instead.
    const { scrollTo, condensed, flips } = await scrollHarness();
    await scrollTo(40);
    expect(condensed()).toBe(false);
    expect(flips()).toBe(0);
  });

  it('holds the bar through the pullback the collapse itself causes', async () => {
    // The other edge of the same band: once it does collapse, anchoring takes
    // back the height it gave up, and the hero has to still be condensed at the
    // far end of that or the loop starts from the other side.
    const { scrollTo, condensed, offset, flips } = await scrollHarness();
    await scrollTo(173);
    expect(offset()).toBeLessThan(173);
    expect(condensed()).toBe(true);
    expect(flips()).toBe(1);
  });

  it('opens back up at the top, and does not bounce there either', async () => {
    const { header, scrollTo, flips } = await scrollHarness();
    await scrollTo(173);
    await scrollTo(0);

    expect(header.className).toContain('py-3');
    expect(screen.getByRole('heading', { level: 1 }).className).toContain('text-[24px]');
    expect(screen.getByText('v3').closest('.grid')?.className).toContain('grid-rows-[1fr]');
    expect(flips()).toBe(2);
  });

  it('never condenses a header that was not asked to stick', async () => {
    render(
      <MemoryRouter>
        <div data-testid="plain" style={{ overflowY: 'auto' }}>
          <PageHeader title="Refund Assistant" lede="Reads a refund request." />
        </div>
      </MemoryRouter>,
    );
    const scroller = screen.getByTestId('plain');
    Object.defineProperty(scroller, 'scrollTop', { value: 4000, configurable: true });
    await act(async () => {
      scroller.dispatchEvent(new Event('scroll'));
      await new Promise((resolve) => requestAnimationFrame(resolve));
    });
    expect(screen.getByRole('heading', { level: 1 }).className).toContain('text-[24px]');
  });
});

describe('PageActions', () => {
  it('keeps the cluster in source order, primary last', () => {
    // The order *is* the component. If a wrapper ever re-orders children, the
    // primary stops being the thing at the right edge on every page at once.
    render(
      <PageActions>
        <button type="button">Test run</button>
        <button type="button">Save changes</button>
      </PageActions>,
    );
    const labels = screen.getAllByRole('button').map((node) => node.textContent);
    expect(labels).toEqual(['Test run', 'Save changes']);
  });

  it('right-aligns and never shrinks', () => {
    const { container } = render(
      <PageActions>
        <button type="button">Save</button>
      </PageActions>,
    );
    const cluster = container.firstElementChild;
    expect(cluster?.className).toContain('justify-end');
    expect(cluster?.className).toContain('shrink-0');
  });
});

describe('Section', () => {
  it('page density puts the heading outside the bordered container', () => {
    render(
      <Section title="Tools" count="· 8 selected" description="What this agent may do.">
        <p>rows</p>
      </Section>,
    );
    const heading = screen.getByRole('heading', { name: /Tools/ });
    expect(heading.className).toContain('text-xl');
    expect(screen.getByText('· 8 selected')).toBeInTheDocument();
    expect(screen.getByText('What this agent may do.')).toBeInTheDocument();
    // The container holding the children is a sibling of the heading block,
    // not its ancestor — that is what "heading outside the card" means.
    expect(heading.parentElement?.contains(screen.getByText('rows'))).toBe(false);
  });

  it('compact density keeps the small in-card title for the drawer', () => {
    render(
      <Section title="Tools" density="compact">
        <p>rows</p>
      </Section>,
    );
    const heading = screen.getByRole('heading', { name: 'Tools' });
    // --t-sm, off the scale rather than an arbitrary px value: the drawer's
    // column is too narrow for the 20px page-density title.
    expect(heading.className).toContain('text-sm');
    expect(heading.className).not.toContain('text-xl');
  });

  it('resolves anchorId in BOTH densities — the canvas drawer scrolls to it', () => {
    const { container, rerender } = render(
      <Section title="Tools" anchorId="member-tools">
        <p>rows</p>
      </Section>,
    );
    expect(container.querySelector('#member-tools')).not.toBeNull();
    rerender(
      <Section title="Tools" anchorId="member-tools" density="compact">
        <p>rows</p>
      </Section>,
    );
    expect(container.querySelector('#member-tools')).not.toBeNull();
  });

  it('names itself to assistive tech via aria-labelledby, in both densities (task 3.4 a11y)', () => {
    const { container, rerender } = render(
      <Section title="Tools" anchorId="member-tools">
        <p>rows</p>
      </Section>,
    );
    const section = container.querySelector('section');
    const heading = screen.getByRole('heading', { name: 'Tools' });
    expect(section?.getAttribute('aria-labelledby')).toBe(heading.id);
    expect(heading.id).toBeTruthy();

    rerender(
      <Section title="Tools" anchorId="member-tools" density="compact">
        <p>rows</p>
      </Section>,
    );
    const compactSection = container.querySelector('section');
    const compactHeading = screen.getByRole('heading', { name: 'Tools' });
    expect(compactSection?.getAttribute('aria-labelledby')).toBe(compactHeading.id);
  });

  it('still labels itself with no anchorId at all (useId fallback)', () => {
    const { container } = render(
      <Section title="Untitled section">
        <p>rows</p>
      </Section>,
    );
    const section = container.querySelector('section');
    const heading = screen.getByRole('heading', { name: 'Untitled section' });
    expect(section?.getAttribute('aria-labelledby')).toBe(heading.id);
  });

  it('renders a footnote in both densities', () => {
    const { rerender } = render(
      <Section title="Skills" footnote="Pinned to the version you attach.">
        <p>rows</p>
      </Section>,
    );
    expect(screen.getByText('Pinned to the version you attach.')).toBeInTheDocument();
    rerender(
      <Section title="Skills" density="compact" footnote="Pinned to the version you attach.">
        <p>rows</p>
      </Section>,
    );
    expect(screen.getByText('Pinned to the version you attach.')).toBeInTheDocument();
  });
});

describe('StickyActionBar', () => {
  it('renders nothing when not visible', () => {
    const { container } = render(<StickyActionBar visible={false} actions={<button>Save</button>} />);
    expect(container).toBeEmptyDOMElement();
  });

  it('offsets by the sidebar token, never a hardcoded width', () => {
    render(<StickyActionBar left="You have unsaved changes." actions={<button>Save</button>} />);
    const region = screen.getByRole('region', { name: 'Unsaved changes' });
    expect(region).toHaveStyle({ left: 'var(--rail-w)' });
    expect(region.className).not.toMatch(/left-\[\d+px\]/);
  });

  it('names its region and shows both sides', () => {
    render(
      <StickyActionBar
        label="Draft actions"
        left="2 changes"
        actions={<button type="button">Save</button>}
      />,
    );
    const region = screen.getByRole('region', { name: 'Draft actions' });
    expect(within(region).getByText('2 changes')).toBeInTheDocument();
    expect(within(region).getByRole('button', { name: 'Save' })).toBeInTheDocument();
  });
});
