import { act, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it } from 'vitest';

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
     page title is distinguished by size alone. `text-2xl` is --t-display (28px)
     and the largest step in the system: one per page, nothing above it. */
  it('sets the page title at the scale ceiling', () => {
    router(<PageHeader title="Refund Assistant" />);
    const heading = screen.getByRole('heading', { level: 1 });
    expect(heading.className).not.toContain('font-display');
    expect(heading.className).toContain('text-2xl');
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

  /* A stuck hero narrows: the eyebrow and the lede fold away and the title
     drops a step, because on a scrolled form the only parts still working are
     "which record am I in" and "save it". jsdom lays nothing out, so the two
     rects and the scroll offset the hook reads are supplied here — what is
     under test is the response to them, not the geometry. */
  const stickyInAScroller = () => {
    const view = render(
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
    const scroller = screen.getByTestId('scroller');
    const header = screen.getByRole('banner');
    const atTop = () => ({ top: 0 }) as DOMRect;
    scroller.getBoundingClientRect = atTop;
    header.getBoundingClientRect = atTop;
    const scrollTo = async (offset: number) => {
      Object.defineProperty(scroller, 'scrollTop', { value: offset, configurable: true });
      await act(async () => {
        scroller.dispatchEvent(new Event('scroll'));
        await new Promise((resolve) => requestAnimationFrame(resolve));
      });
    };
    return { ...view, header, scrollTo };
  };

  it('is the full hero until it is actually stuck', () => {
    const { header } = stickyInAScroller();
    expect(header.className).toContain('sticky');
    expect(screen.getByRole('heading', { level: 1 }).className).toContain('text-2xl');
    // The offset is 0, so the matching top edges are the page at rest, not a
    // header that has travelled — nothing folds.
    expect(screen.getByText('v3').closest('.grid')?.className).toContain('grid-rows-[1fr]');
  });

  it('narrows to a bar once it reaches the top of its scroll container', async () => {
    const { header, scrollTo } = stickyInAScroller();
    await scrollTo(240);

    expect(header.className).toContain('py-2.5');
    expect(header.className).not.toContain('py-4');
    expect(screen.getByRole('heading', { level: 1 }).className).toContain('text-lg');
    // Folded, not unmounted: the facts and the prose stay in the DOM and in the
    // a11y tree, so tabbing back into them scrolls the hero open again.
    const fold = (text: string) => screen.getByText(text).closest('.grid')?.className;
    expect(fold('v3')).toContain('grid-rows-[0fr]');
    expect(fold('Reads a refund request and decides.')).toContain('grid-rows-[0fr]');
    // The cluster is the whole point of pinning it — it never folds.
    expect(screen.getByRole('button', { name: 'Save' })).toBeInTheDocument();
  });

  it('opens back up when the page is scrolled to the top again', async () => {
    const { header, scrollTo } = stickyInAScroller();
    await scrollTo(240);
    await scrollTo(0);

    expect(header.className).toContain('py-4');
    expect(screen.getByRole('heading', { level: 1 }).className).toContain('text-2xl');
    expect(screen.getByText('v3').closest('.grid')?.className).toContain('grid-rows-[1fr]');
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
    Object.defineProperty(scroller, 'scrollTop', { value: 400, configurable: true });
    await act(async () => {
      scroller.dispatchEvent(new Event('scroll'));
      await new Promise((resolve) => requestAnimationFrame(resolve));
    });
    expect(screen.getByRole('heading', { level: 1 }).className).toContain('text-2xl');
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
