/**
 * EntityCard — the card a `CardGrid` listing composes for one item (task 6.2,
 * L5). Two defects the mock had that must not be reproduced (review §5):
 *
 * 1. The card itself is a plain `<div>` — the *title* is the real `<Link>`,
 *    stretched over the whole card with `after:absolute after:inset-0`. Never
 *    nest a `<button>` inside an `<a>`; this is how the whole-card-click
 *    affordance is done without that.
 * 2. `actions` reveal on `group-hover` *and* `group-focus-within`, and are
 *    never `display:none` — a keyboard user must be able to reach them, and
 *    they sit in a `relative z-10` wrapper so they stay clickable above the
 *    title's overlay anchor.
 */

import type { ReactNode } from 'react';
import { Link } from 'react-router';

import { cn } from '../../lib/utils';

export interface EntityCardProps {
  /** The whole card navigates here (via the title's stretched `<Link>`). */
  to: string;
  leading?: ReactNode;
  title: ReactNode;
  /** e.g. `<Identifier>v35</Identifier>`. */
  badge?: ReactNode;
  /** Clamped to 2 lines. */
  description?: ReactNode;
  /** Typically a row of `CountChip`s. */
  chips?: ReactNode;
  /** A slot between `chips` and `footer` for a sparkline + stats row. */
  metrics?: ReactNode;
  /** e.g. a model pill, a sparkline. */
  footer?: ReactNode;
  /** Hover/focus-revealed controls — never the card's only way to act. */
  actions?: ReactNode;
  /** Task 7.4: a leading affordance next to `actions` whose own visibility
   *  the caller controls (e.g. a pin toggle that stays visible once pinned,
   *  unlike `actions`, which is always hover/focus-only). */
  pin?: ReactNode;
  /** Border treatment only (TC-D9: never the sole signal — the caller still
   *  surfaces the reason via a chip, badge or the identity tile). Tokenises
   *  the mock's yellow/red card border. */
  tone?: 'neutral' | 'warning' | 'critical';
  className?: string;
}

const TONE_BORDER: Record<NonNullable<EntityCardProps['tone']>, string> = {
  neutral: 'border-hairline hover:border-hairline-2',
  warning: 'border-warning-ink/35 hover:border-warning-ink/50',
  critical: 'border-critical-ink/35 hover:border-critical-ink/50',
};

export function EntityCard({
  to,
  leading,
  title,
  badge,
  description,
  chips,
  metrics,
  footer,
  actions,
  pin,
  tone = 'neutral',
  className,
}: EntityCardProps) {
  return (
    <div
      className={cn(
        'group relative flex min-h-[128px] flex-col gap-3 rounded border bg-surface p-4 shadow-card transition',
        TONE_BORDER[tone],
        className,
      )}
    >
      <div className="flex items-start gap-3">
        {leading}
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <Link
              to={to}
              className="truncate text-[14px] font-medium text-ink after:absolute after:inset-0 hover:underline"
            >
              {title}
            </Link>
            {badge}
          </div>
          {description && (
            <div className="mt-0.5 line-clamp-2 text-[12px] text-ink-3">{description}</div>
          )}
        </div>
      </div>

      {chips && <div className="flex flex-wrap items-center gap-1.5">{chips}</div>}

      {metrics}

      {footer && (
        <div className="mt-auto flex items-center justify-between gap-2 text-[12px] text-ink-3">
          {footer}
        </div>
      )}

      {(actions || pin) && (
        <div className="absolute right-3 top-3 z-10 flex items-center gap-1">
          {pin}
          {actions && (
            <div className="flex gap-1 opacity-0 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100">
              {actions}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
