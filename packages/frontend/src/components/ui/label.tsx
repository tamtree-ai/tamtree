import { forwardRef, type LabelHTMLAttributes } from 'react';

import { cn } from '../../lib/utils';

/* The micro-label — 11px, uppercase, semibold, widely tracked.

   Meridian calls this the signature of the system, and means it literally:
   every field label, table header, section eyebrow and stat-tile caption is
   this one treatment. It is what makes a dense screen scannable, because the
   labels stop competing with the values they name — at 11px in --ink-3 they
   read as scaffolding, and the eye goes to the data.

   That holds for a *field* label, which names a box you type into. It does not
   hold for a switch row, where the label is not scaffolding around the control
   — it *is* the thing being switched, and it is a sentence. Rendered as the
   micro-label, "Auto-approve refunds under $50" becomes
   "AUTO-APPROVE REFUNDS UNDER $50", which shouts, and reads as a caption for a
   toggle rather than as the statement the toggle turns on. So there are two
   treatments and exactly two, and `variant` is how you say which. */
export interface LabelProps extends LabelHTMLAttributes<HTMLLabelElement> {
  /**
   * `micro` (default) — the 11px uppercase signature, for field labels.
   * `row` — sentence case at body size, for a switch or checkbox row whose
   * label is the proposition itself. Matches `Choice`'s option name, because
   * they are the same kind of thing.
   */
  variant?: 'micro' | 'row';
  /**
   * Render as a `<span>` for a label that names a *group* rather than a
   * control — a `radiogroup`, a fieldset. A `<label>` with no `htmlFor` is a
   * label pointing at nothing.
   */
  as?: 'label' | 'span';
}

const VARIANTS = {
  micro: 'text-xs font-semibold tracking-[0.06em] text-ink-3 uppercase',
  row: 'text-sm font-[560] text-ink',
} as const;

export const Label = forwardRef<HTMLLabelElement, LabelProps>(
  ({ className, variant = 'micro', as = 'label', ...props }, ref) => {
    const Tag = as as 'label';
    return <Tag ref={ref} className={cn(VARIANTS[variant], className)} {...props} />;
  },
);
Label.displayName = 'Label';
