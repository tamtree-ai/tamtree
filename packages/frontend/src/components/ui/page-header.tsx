/**
 * The hero at the top of a detail page: an optional back link, a metadata
 * eyebrow, the display title, a prose lede, and an action row.
 *
 * Task 5.1 (C1). Every detail page in the app rolls its own header today; this
 * is the shape the mock prescribes and the one they should all converge on.
 *
 * Two deliberate departures from the mock (D-AI14): the title is `text-2xl`
 * (32px), not the mock's 38px — the D7 type scale is normative and tops out
 * here — and the lede is `text-lg` (18px), because there is no 16px step and
 * adding one to fit a single paragraph is not justified.
 *
 * `sticky` pins the whole hero to the top of the scrolling region. An editor
 * page is long enough that the primary action scrolls off it, and a save button
 * you have to go looking for is a save button people stop pressing — so the
 * title, the lede and the action cluster travel with the page. It bleeds
 * `-mx-8 px-8` over the 8pt frame's padding so nothing shows through beside the
 * bar as content passes under it, and pairs with `DETAIL_RAIL_SCROLLING`: two
 * sticky columns fight over the same strip of viewport, and the hero wins
 * because it is the one holding the primary.
 *
 * **A stuck hero narrows.** At rest it is the full hero — eyebrow, title, lede,
 * actions. The moment it reaches the top of the scroll region it collapses to a
 * single bar: the eyebrow and the lede fold away, the title drops to `text-lg`,
 * the padding halves. A form page spends most of its life scrolled, and at full
 * height this bar eats ~140px of the viewport you are trying to type into —
 * while the only part of it that is still doing work down there is the title
 * (which record am I in) and the cluster (save it). The facts and the prose are
 * orientation you read once, on arrival.
 *
 * The collapse is animated rather than snapped for a mechanical reason, not a
 * decorative one: a sticky box still occupies its flow height, so shrinking it
 * pulls every field below it upward. Over `--base` that reads as the header
 * getting out of the way; instantly, it reads as the page jumping.
 */

import { useEffect, useRef, useState, type ReactNode, type RefObject } from 'react';
import { Link } from 'react-router';

import { cn } from '../../lib/utils';
import { PageActions } from './page-actions';

export interface PageHeaderProps {
  /** Renders "← {label}" above the title. `onClick` wins over `to` when both
   *  are given — a dirty-form page needs to confirm before it navigates. */
  back?: { to: string; label: string; onClick?: (e: React.MouseEvent) => void };
  /** Small facts above the title — usually a `MetaBar`. Folds away once the
   *  hero is stuck. */
  eyebrow?: ReactNode;
  title: ReactNode;
  /** One or two sentences in plain language. Constrained to a readable measure.
   *  Folds away once the hero is stuck. */
  lede?: ReactNode;
  /** Buttons, right-aligned on wide viewports and wrapped underneath on narrow.
   *  Rendered through `PageActions`, whose cluster order they must follow:
   *  secondaries, then any overflow menu, then the one primary, last. */
  actions?: ReactNode;
  /** Pin the hero to the top of the scroll region while the page moves under
   *  it, narrowing it to a bar once it gets there. Detail/editor pages only — a
   *  listing's header has nothing on it worth the vertical space. */
  sticky?: boolean;
  className?: string;
}

/** Every scroll container in the app scrolls its own box, not the document —
 *  `AppShell`'s `<main>` is the one under a detail page — so "has the sticky
 *  header reached the top" is measured against that box, not the viewport. */
function nearestScroller(el: HTMLElement): HTMLElement | null {
  for (let node = el.parentElement; node; node = node.parentElement) {
    const { overflowY } = getComputedStyle(node);
    if (overflowY === 'auto' || overflowY === 'scroll' || overflowY === 'overlay') return node;
  }
  return null;
}

/**
 * True while `ref` is pinned at the top of whatever is scrolling it.
 *
 * Measured from the two rects rather than from `scrollTop` against a threshold:
 * the distance the hero has to travel before it sticks is the page frame's
 * padding, which is a constant this component does not own and should not have
 * a second copy of. Compare the edges and the number stops mattering.
 *
 * It cannot oscillate. Narrowing the hero does not move its top edge — that
 * edge is what the test reads — so the condition that turned it on stays true
 * at the smaller size.
 *
 * The `scrollTop > 0` half is not redundant with the edge test. A hero cannot
 * be stuck at the scroll origin, and requiring the offset keeps any environment
 * that reports every rect as zero — jsdom, chiefly — from starting out
 * condensed.
 */
function useStuck(ref: RefObject<HTMLElement | null>, enabled: boolean) {
  const [stuck, setStuck] = useState(false);

  useEffect(() => {
    if (!enabled) {
      setStuck(false);
      return;
    }
    const el = ref.current;
    if (!el) return;

    const scroller = nearestScroller(el);
    const target: HTMLElement | Window = scroller ?? window;
    let frame = 0;

    const measure = () => {
      frame = 0;
      const offset = scroller ? scroller.scrollTop : window.scrollY;
      const edge = scroller ? scroller.getBoundingClientRect().top : 0;
      // A hair of tolerance: fractional scroll offsets and browser zoom both
      // land the stuck edge a few tenths either side of its container's.
      setStuck(offset > 0 && el.getBoundingClientRect().top - edge <= 1);
    };
    // Scroll fires per frame; the read is a layout flush, so coalesce it.
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(measure);
    };

    measure();
    target.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll, { passive: true });
    return () => {
      target.removeEventListener('scroll', onScroll);
      window.removeEventListener('resize', onScroll);
      if (frame) cancelAnimationFrame(frame);
    };
  }, [ref, enabled]);

  return stuck;
}

/** The grid-rows 0fr↔1fr collapse, which is the only way to transition to and
 *  from a content height nobody has measured. */
const HERO_FOLD =
  'grid transition-[grid-template-rows,opacity] duration-[var(--base)] [transition-timing-function:var(--ease)]';
const HERO_FOLD_OPEN = 'grid-rows-[1fr] opacity-100';
const HERO_FOLD_SHUT = 'grid-rows-[0fr] opacity-0';

export function PageHeader({
  back,
  eyebrow,
  title,
  lede,
  actions,
  sticky = false,
  className,
}: PageHeaderProps) {
  const ref = useRef<HTMLElement>(null);
  const condensed = useStuck(ref, sticky);

  return (
    <header
      ref={ref}
      className={cn(
        'flex flex-wrap items-start justify-between gap-x-6 gap-y-4',
        // The hairline is there at rest too, rather than appearing on scroll:
        // a border that arrives needs a sentinel and an observer to know when,
        // and under a hero it is a reasonable thing to draw either way. It is
        // also all the separation the stuck bar gets — the system ships two
        // shadows, both of them pointing the wrong way for a top edge, and the
        // narrowing is itself the signal that the page is moving underneath.
        sticky &&
          'sticky top-0 z-30 -mx-8 border-b border-line bg-page px-8 transition-[padding] duration-[var(--base)] [transition-timing-function:var(--ease)]',
        sticky && (condensed ? 'py-2.5' : 'py-4'),
        className,
      )}
    >
      <div className="min-w-0 flex-1">
        {back && (
          <Link
            to={back.to}
            onClick={back.onClick}
            className="mb-3 inline-flex items-center gap-1 text-sm text-brand hover:underline"
          >
            <span aria-hidden>←</span>
            {back.label}
          </Link>
        )}
        {/* The folds keep their spacing as padding *inside* the clip — a margin
            out here would survive the collapse and leave a gap under nothing.
            `-mx-1.5 px-1.5` buys a focus ring room inside that clip and hands
            the space straight back: the lede is click-to-edit on two pages, and
            `overflow-hidden` would otherwise shave its outline.

            Folded content stays in the DOM and in the a11y tree. Tabbing to the
            lede's edit control while it is folded scrolls it into view, which
            scrolls the hero off its stuck edge, which opens the fold. */}
        {eyebrow && (
          <div className={cn(HERO_FOLD, condensed ? HERO_FOLD_SHUT : HERO_FOLD_OPEN)}>
            <div className="-mx-1.5 overflow-hidden px-1.5 pb-3">{eyebrow}</div>
          </div>
        )}
        <h1
          className={cn(
            'font-semibold tracking-tight text-ink transition-[font-size,line-height] duration-[var(--base)] [transition-timing-function:var(--ease)]',
            condensed ? 'text-lg leading-snug' : 'text-2xl leading-tight',
          )}
        >
          {title}
        </h1>
        {lede && (
          <div className={cn(HERO_FOLD, condensed ? HERO_FOLD_SHUT : HERO_FOLD_OPEN)}>
            <div className="-mx-1.5 -mb-1.5 overflow-hidden px-1.5 pt-3 pb-1.5">
              <p className="max-w-[640px] text-lg text-ink-2">{lede}</p>
            </div>
          </div>
        )}
      </div>
      {actions && <PageActions>{actions}</PageActions>}
    </header>
  );
}
