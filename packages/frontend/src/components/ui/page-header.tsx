/**
 * The hero at the top of a detail page: an optional back link, a metadata
 * eyebrow, the display title, a prose lede, and an action row.
 *
 * Task 5.1 (C1). Every detail page in the app rolls its own header today; this
 * is the shape the mock prescribes and the one they should all converge on.
 *
 * Two deliberate departures from the mock (D-AI14): the title is `text-3xl`
 * (32px), not the mock's 38px — the D7 type scale is normative and tops out
 * here — and the lede is `text-lg` (18px), because there is no 16px step and
 * adding one to fit a single paragraph is not justified.
 */

import type { ReactNode } from 'react';
import { Link } from 'react-router';

import { cn } from '../../lib/utils';

export interface PageHeaderProps {
  /** Renders "← {label}" above the title. `onClick` wins over `to` when both
   *  are given — a dirty-form page needs to confirm before it navigates. */
  back?: { to: string; label: string; onClick?: (e: React.MouseEvent) => void };
  /** Small facts above the title — usually a `MetaBar`. */
  eyebrow?: ReactNode;
  title: ReactNode;
  /** One or two sentences in plain language. Constrained to a readable measure. */
  lede?: ReactNode;
  /** Buttons, right-aligned on wide viewports and wrapped underneath on narrow. */
  actions?: ReactNode;
  className?: string;
}

export function PageHeader({
  back,
  eyebrow,
  title,
  lede,
  actions,
  className,
}: PageHeaderProps) {
  return (
    <header className={cn('flex flex-wrap items-start justify-between gap-x-6 gap-y-4', className)}>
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
        <h1 className="font-display text-3xl leading-tight font-semibold tracking-tight text-ink">
          {title}
        </h1>
        {lede && <p className="mt-3 max-w-[640px] text-lg text-ink-2">{lede}</p>}
      </div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}
