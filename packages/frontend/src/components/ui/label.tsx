import { forwardRef, type LabelHTMLAttributes } from 'react';

import { cn } from '../../lib/utils';

/* The micro-label — 11px, uppercase, semibold, widely tracked.

   Meridian calls this the signature of the system, and means it literally:
   every field label, table header, section eyebrow and stat-tile caption is
   this one treatment. It is what makes a dense screen scannable, because the
   labels stop competing with the values they name — at 11px in --ink-3 they
   read as scaffolding, and the eye goes to the data. */
export const Label = forwardRef<HTMLLabelElement, LabelHTMLAttributes<HTMLLabelElement>>(
  ({ className, ...props }, ref) => (
    <label
      ref={ref}
      className={cn(
        'text-xs font-semibold tracking-[0.06em] text-ink-3 uppercase',
        className,
      )}
      {...props}
    />
  ),
);
Label.displayName = 'Label';
