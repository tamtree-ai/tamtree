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
 */

import type { ReactNode } from 'react';
import { Link } from 'react-router';

import { cn } from '../../lib/utils';
import { PageActions } from './page-actions';

export interface PageHeaderProps {
  /** Renders "← {label}" above the title. `onClick` wins over `to` when both
   *  are given — a dirty-form page needs to confirm before it navigates. */
  back?: { to: string; label: string; onClick?: (e: React.MouseEvent) => void };
  /** Small facts above the title — usually a `MetaBar`. */
  eyebrow?: ReactNode;
  title: ReactNode;
  /** One or two sentences in plain language. Constrained to a readable measure. */
  lede?: ReactNode;
  /** Buttons, right-aligned on wide viewports and wrapped underneath on narrow.
   *  Rendered through `PageActions`, whose cluster order they must follow:
   *  secondaries, then any overflow menu, then the one primary, last. */
  actions?: ReactNode;
  /** Pin the hero to the top of the scroll region while the page moves under
   *  it. Detail/editor pages only — a listing's header has nothing on it worth
   *  the vertical space. */
  sticky?: boolean;
  className?: string;
}

export function PageHeader({
  back,
  eyebrow,
  title,
  lede,
  actions,
  sticky = false,
  className,
}: PageHeaderProps) {
  return (
    <header
      className={cn(
        'flex flex-wrap items-start justify-between gap-x-6 gap-y-4',
        // The hairline is there at rest too, rather than appearing on scroll:
        // a border that arrives needs a sentinel and an observer to know when,
        // and under a hero it is a reasonable thing to draw either way.
        sticky && 'sticky top-0 z-30 -mx-8 border-b border-line bg-page px-8 py-4',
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
        {eyebrow && <div className="mb-3">{eyebrow}</div>}
        <h1 className="text-2xl leading-tight font-semibold tracking-tight text-ink">
          {title}
        </h1>
        {lede && <p className="mt-3 max-w-[640px] text-lg text-ink-2">{lede}</p>}
      </div>
      {actions && <PageActions>{actions}</PageActions>}
    </header>
  );
}
